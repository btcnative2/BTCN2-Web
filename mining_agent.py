"""Explicitly enabled, loopback-only controller for a locally trusted V3 bridge.
Never downloads or runs software from web input. No general RPC or shell API.
"""
import asyncio, collections, hashlib, hmac, ipaddress, json, os, re, secrets, socket, subprocess, threading, time
from pathlib import Path

from distributed import Coordinator, LANServer, load_config, run as run_lan, DistributedError
from cpu_v3 import GENESIS, STALL_TIP, run as run_cpu, WorkerError
from parallel_sha import cpu_limit, check_threads
from asic_multi import Bridge, lan_ip, MAX_DEVICES
import stratum_setup as setup
import hybrid_cpu

class MiningError(Exception): pass

def config_path():
    return Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'BTCN2-Web'/'mining.json'

def read_config():
    p=config_path()
    try: c=json.loads(p.read_text('utf-8-sig'))
    except (OSError,ValueError): raise MiningError('Configure mining.json first (see README-V0.7-VI.md).')
    try:
        exe=Path(c['bridge_exe']); addr=ipaddress.IPv4Address(c['listen']); digest=c['sha256']; genesis=c['genesis']
        if not exe.is_absolute() or exe.name.lower()!='btcn2-stratum-v3.exe' or not exe.is_file(): raise ValueError()
        if not (addr.is_loopback or any(addr in ipaddress.IPv4Network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))): raise ValueError()
        if not re.fullmatch('[0-9a-fA-F]{64}',digest) or not re.fullmatch('[0-9a-fA-F]{64}',genesis): raise ValueError()
        return exe,str(addr),digest.lower(),genesis.lower()
    except (KeyError,TypeError,ValueError,OSError): raise MiningError('Invalid mining.json: trusted bridge path, hash, genesis and private LAN IPv4 are required.')

class Agent:
    def __init__(self,rpc,cookie,port,cpu_rpc=None,on_mined=None,publication_guard=None):
        self.publication_guard=publication_guard
        self.hybrid_requested=None;self.hybrid_effective=None;self.hybrid_metrics=None;self.hybrid_state=None;self.on_mined=on_mined; self.asic=None; self.stratum_port=3333; self.stratum_max=MAX_DEVICES; self.firewall_status=None
        self.lan=None;self.lan_server=None;self.cpu_rpc=cpu_rpc or rpc; self.cpu_thread=None; self.cpu_stop=threading.Event(); self.mode=None; self.cpu_threads=1; self.stats={}; self.rpc=rpc;self.cookie=cookie;self.port=port;self.token=None;self.lock=threading.RLock();self.proc=None;self.lines=collections.deque(maxlen=100);self.started=None;self.listen=None;self.last_stop=0;self.stopping=False
    def enable(self):
        self.token=secrets.token_urlsafe(32)
        return self.token
    def authorized(self,token):
        return self.token is not None and isinstance(token,str) and hmac.compare_digest(self.token,token)
    def _running(self): return (self.cpu_thread is not None and self.cpu_thread.is_alive()) or (self.proc is not None and self.proc.poll() is None)
    def status(self,private=False):
        with self.lock:
            running=self._running(); s={'enabled':self.token is not None,'authorized':bool(private and self.token is not None),'running':running,'cpu_solo_supported':True,'max_devices':self.stratum_max if self.mode=='asic_multi' else 1,'distributed_configured':config_path().with_name('distributed.json').is_file(),'state':'stopping' if running and self.stopping else 'running' if running else 'stopped','configured':config_path().is_file()}
            if private: s.update({'listen':self.listen,'port':self.stratum_port,'firewall_status':self.firewall_status,'uptime_seconds':int(time.monotonic()-self.started) if running and self.started else None,'exit_code':self.proc.poll() if self.proc else None,'log':list(self.lines),'mode':self.mode,'cpu_threads':self.cpu_threads,'cpu_max_threads':cpu_limit(),'hybrid_requested':self.hybrid_requested if self.mode=='cpu' else None,'hybrid_effective':self.hybrid_effective if running and self.mode=='cpu' else None,'hybrid_metrics':self.hybrid_metrics if running and self.mode=='cpu' else None,'hybrid_state':self.hybrid_state if running and self.mode=='cpu' else None,'stats':dict(self.stats),'workers':self.lan.snapshot() if self.lan else [],'lan_capacity':self.lan.capacity() if self.lan else None,'lan_port':self.lan_server.server_port if self.lan_server else None,'asic_devices':self.asic.monitor.snapshot() if self.asic else []})
            return s
    def _log(self,line):
        # No arbitrary stdout, credentials, raw job or private network data in browser logs.
        with self.lock: self.lines.append(time.strftime('%H:%M:%S')+' '+line)
        match=re.fullmatch(r'(?:LAN block|Block) accepted on local active chain: ([0-9a-f]{64})',line)
        if match and self.on_mined:
            try:self.on_mined(match[1],self.mode)
            except Exception:
                with self.lock:self.lines.append('Mining history write failed; block submission unaffected.')
    def _watch(self,p):
        # Drain output without buffering arbitrary native log data or leaking secrets.
        try:
            while p.stdout.read(4096): pass
        except (OSError,ValueError): pass
        finally:
            if p.stdout: p.stdout.close()
        code=p.wait()
        with self.lock:
            if self.proc is p:
                self.stopping=False;  self.last_stop=time.monotonic(); self._log('Bridge exited (code %d). Run the official bridge separately for detailed diagnostics.'%code)
    def readiness(self,address,allow_stalled=False):
        try:
            info=self.rpc('getblockchaininfo'); net=self.rpc('getnetworkinfo'); valid=self.rpc('validateaddress',address)
            if info.get('chain')!='main' or self.rpc('getblockhash',0)!=GENESIS: raise MiningError('Node mainnet/genesis mismatch.')
            if type(info.get('blocks')) is not int or info.get('blocks')!=info.get('headers'): raise MiningError('Node still syncing / IBD.')
            # Core verifies history in the foreground when it reports that no audit is required.
            if info.get('randomx_background_required') is not False:
                height = info.get('randomx_background_height')
                if type(height) is not int or height < info['blocks'] or info.get('randomx_background_remaining') != 0:
                    raise MiningError('RandomX audit is incomplete or unavailable.')
            if info.get('capacity_ticket_version_next')!=3: raise MiningError('Next block does not report Capacity Ticket V3.')
            if net.get('networkactive') is False or not net.get('connections',0): raise MiningError('Node has no peers.')
            if info.get('warnings') not in (None,[], '') or net.get('warnings') not in (None,[], ''): raise MiningError('Node reports warnings; mining blocked.')
            if info.get('initialblockdownload') is not False:
                if not (allow_stalled is True and info.get('initialblockdownload') is True and info['blocks']==18923 and info.get('bestblockhash')==STALL_TIP and info.get('warnings') in ([], '') and net.get('warnings') in ([], '') and type(info.get('time')) is int and time.time()-info['time']>86400):
                    raise MiningError('Node still syncing / IBD. Stalled exception requires exact audited tip and explicit opt-in.')
            if valid.get('isvalid') is not True: raise MiningError('Invalid reward address for this node.')
            if not self.cookie.is_file(): raise MiningError('RPC cookie missing.')
            return info
        except MiningError: raise
        except Exception: raise MiningError('Node readiness RPC unavailable.')
    def _cpu_update(self,**values):
        with self.lock:
            for k,v in values.items(): self.stats[k]=v if k.endswith('_hps') else self.stats.get(k,0)+v
    def _get_alloc(self):
        with self.lock:return self.hybrid_requested
    def _auto_alloc(self,expected,rx):
        with self.lock:
            if self.hybrid_requested==expected and expected[2] and not self.stopping:
                self.hybrid_requested=(expected[0],rx,True)
    def _report_alloc(self,effective,metrics,state):
        with self.lock:
            self.hybrid_effective=effective;self.cpu_threads=effective[0];self.hybrid_state=state
            if metrics is not None:self.hybrid_metrics=metrics or None
    def rebalance(self,total,rx,auto):
        try:requested=hybrid_cpu.allocation(total,rx,auto)
        except WorkerError as e:raise MiningError(str(e)) from e
        with self.lock:
            if not self.token or not self._running() or self.mode!='cpu' or self.hybrid_requested is None or self.stopping:raise MiningError('No active Hybrid CPU session.')
            self.hybrid_requested=requested
            return self.status(True)
    def _cpu_run(self,address,allow_stalled,threads):
        try:
            if self.hybrid_requested is not None:
                hybrid_cpu.run(self.cpu_rpc,lambda:self.readiness(address,allow_stalled),address,self.cpu_stop,self._cpu_update,self._log,self._get_alloc,self._auto_alloc,self._report_alloc)
            else:run_cpu(self.cpu_rpc,lambda:self.readiness(address,allow_stalled),address,self.cpu_stop,self._cpu_update,self._log,threads)
        except Exception as e:
            # Do not expose RPC payloads or arbitrary errors containing secrets.
            from cpu_v3 import WorkerError
            self._log('CPU worker stopped: '+(str(e) if isinstance(e,(WorkerError,MiningError)) else 'RPC or worker failure; check node locally.'))
        finally:
            with self.lock:
                self.stopping=False;self.last_stop=time.monotonic();self.stats.update(rx_hps=0,sha_hps=0);self._log('CPU worker ended.')
    def _lan_run(self,address,allow_stalled):
        from cpu_v3 import WorkerError
        http=self.lan_server
        t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
        try:run_lan(self.cpu_rpc,lambda:self.readiness(address,allow_stalled),address,self.cpu_stop,self._cpu_update,self._log,self.lan)
        except Exception as e:self._log('LAN Coordinator stopped: '+(str(e) if isinstance(e,(WorkerError,MiningError)) else 'RPC or worker failure.'))
        finally:
            self.lan.close();http.shutdown();http.server_close();t.join()
            with self.lock:
                self.stopping=False;self.last_stop=time.monotonic();self.stats.update(rx_hps=0,sha_hps=0);self._log('LAN Coordinator ended.')
    def _asic_run(self,sock):
        try:asyncio.run(self.asic.run(sock))
        except Exception:self._log('Multi-ASIC bridge stopped: startup or runtime failure.')
        finally:
            sock.close()
            with self.lock:
                self.stopping=False;self.last_stop=time.monotonic();self.stats.update(rx_hps=0,sha_hps=0);self._log('Multi-ASIC bridge ended.')
    def _asic_block(self,blockhash,worker):
        if self.on_mined:
            try:self.on_mined(blockhash,'asic_multi',worker)
            except Exception:self._log('Mining history write failed; block submission unaffected.')
    def start(self,address,password='',mode='asic',allow_stalled=False,threads=1,stratum=None,hybrid=None):
        if not self.token: raise MiningError('Mining controls disabled.')
        if mode not in ('cpu','asic','distributed','asic_multi') or type(allow_stalled) is not bool: raise MiningError('Invalid mining mode or stalled-chain option.')
        try: check_threads(threads)
        except WorkerError as e: raise MiningError(str(e)) from e
        if hybrid is not None:
            if mode!='cpu' or not isinstance(hybrid,dict) or set(hybrid)!={'rx','auto'}:raise MiningError('Invalid Hybrid CPU settings.')
            try:requested=hybrid_cpu.allocation(threads,hybrid['rx'],hybrid['auto'])
            except WorkerError as e:raise MiningError(str(e)) from e
        else:requested=None
        if mode!='cpu' and threads!=1: raise MiningError('Configure CPU Threads on each LAN worker; ASIC mode uses the native bridge.')
        if not isinstance(address,str) or not re.fullmatch('[A-Za-z0-9]{20,120}',address): raise MiningError('Enter a valid BTCN2 reward address, not a descriptor.')
        if mode in ('asic','asic_multi') and (not isinstance(password,str) or not re.fullmatch('[A-Za-z0-9_.!@#%+=-]{1,80}',password)): raise MiningError('Worker password must contain 1–80 supported characters.')
        if stratum is not None and mode!='asic_multi':raise MiningError('Integrated setup is for Multi-device mode.')
        with self.lock:
            if self._running(): raise MiningError('A managed miner is already running.')
            if time.monotonic()-self.last_stop<5: raise MiningError('Wait for the previous miner to stop before restarting.')
            info=self.readiness(address,allow_stalled)
            if requested is not None:
                try:support=self.rpc('help','dnacapacitymine')
                except Exception:support=None
                if not isinstance(support,str) or 'rx_threads' not in support:raise MiningError('Hybrid requires Core with rx_threads RPC. Apply Core patch and rebuild; legacy CPU remains available.')
            if self.publication_guard:
                from mining_network import PublicationError
                try:self.publication_guard(info)
                except PublicationError as e:raise MiningError(str(e)) from e
            self.hybrid_requested=requested;self.hybrid_effective=None;self.hybrid_metrics=None;self.hybrid_state=None
            self.asic=None
            if mode=='distributed':
                try:
                    listen,port,workers,ctx=load_config(config_path().with_name('distributed.json'))
                    self.lan=Coordinator(workers);self.lan_server=LANServer((listen,port),self.lan,ctx)
                except (DistributedError,OSError) as e:raise MiningError('LAN Coordinator configuration or port unavailable.') from e
                self.proc=None;self.mode=mode;self.listen=listen;self.stats={};self.started=time.monotonic();self.stopping=False;self.cpu_stop.clear()
                self.cpu_thread=threading.Thread(target=self._lan_run,args=(address,allow_stalled),daemon=True)
                self._log('LAN Coordinator started; RandomX on local Core.');self.cpu_thread.start();return self.status(True)
            self.lan=None;self.lan_server=None
            if mode=='cpu':
                self.proc=None;self.listen=None;self.mode='cpu';self.cpu_threads=threads;self.stats={};self.started=time.monotonic();self.stopping=False;self.cpu_stop.clear()
                self.cpu_thread=threading.Thread(target=self._cpu_run,args=(address,allow_stalled,threads),daemon=True)
                self._log('Hybrid CPU V3 started; allocation pending.' if requested is not None else 'Experimental CPU V3 worker started (%d SHA workers; RandomX via Core).'%threads);self.cpu_thread.start();return self.status(True)
            if mode=='asic_multi':
                sock=None
                try:
                    cfg=setup.validate(stratum) if stratum is not None else setup.settings(config_path())
                    if stratum is None and setup.read(config_path()).get('genesis')!=GENESIS:raise setup.SetupError('Choose Stratum settings in Mining Studio first.')
                    listen=cfg['listen'];apis=cfg['axeos_ips'];sock=setup.bind(cfg)
                    if stratum is not None:setup.save(config_path(),cfg)
                except (OSError,ValueError,TypeError,KeyError) as e:
                    if sock:sock.close()
                    raise MiningError(str(e) if isinstance(e,setup.SetupError) else 'Cannot save local Stratum configuration.') from e
                self.stratum_port=cfg['port'];self.stratum_max=cfg['max_devices'];self.firewall_status=setup.firewall(cfg)
                self._log('Node readiness passed; local Stratum socket bound; '+self.firewall_status)
                self.proc=None;self.mode=mode;self.listen=listen;self.stats={};self.started=time.monotonic();self.stopping=False;self.cpu_stop.clear()
                self.asic=Bridge(self.cpu_rpc,lambda:self.readiness(address,allow_stalled),address,password,listen,self.cpu_stop,self._cpu_update,self._log,self._asic_block,apis,difficulty=64,port=self.stratum_port,max_devices=self.stratum_max)
                self.cpu_thread=threading.Thread(target=self._asic_run,args=(sock,),daemon=True);self.cpu_thread.start();return self.status(True)
            exe,listen,digest,genesis=read_config()
            if genesis!=GENESIS: raise MiningError('Configured genesis differs from official V4.2.0 mainnet.')
            with exe.open('rb') as f:
                h=hashlib.sha256()
                for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
                if h.hexdigest()!=digest: raise MiningError('Bridge SHA-256 mismatch. Refusing to run.')
            try:
                with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as s: s.bind((listen,3333))
            except OSError: raise MiningError('LAN address unavailable or Stratum port 3333 already occupied.')
            args=[str(exe),'--network','main','--datadir',str(self.cookie.parent),'--rpc-port',str(self.port),'--address',address,'--listen',listen,'--port','3333','--share-difficulty','64']
            env=dict(os.environ);env['BTCN2_STRATUM_PASSWORD']=password
            if info.get('initialblockdownload') is True: args.append('--allow-stalled-chain')
            # Explicit, exact-tip exception only; never modify Core settings.
            try: p=subprocess.Popen(args,cwd=str(exe.parent),env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,shell=False)
            except OSError: raise MiningError('Cannot start trusted native bridge.')
            self.stratum_port=3333;self.firewall_status=None;self.mode='asic';self.stats={};self.proc=p;self.started=time.monotonic();self.listen=listen;self.stopping=False;self._log('Started native V3 bridge process. Device readiness is not yet verified.')
            threading.Thread(target=self._watch,args=(p,),daemon=True).start()
            return self.status(True)
    def stop(self):
        with self.lock:
            if self._running() and not self.stopping:
                self.stopping=True
                if self.mode in ('cpu','distributed','asic_multi'):
                    self.cpu_stop.set()
                    if self.lan:self.lan.close()
                    self._log('CPU stop requested; waiting for any in-flight RPC.');return self.status(True)
                try: self.proc.terminate()
                except OSError: self.stopping=False; raise MiningError('Unable to terminate managed bridge.')
                self._log('Stop requested for managed bridge only. Core remains running.')
            return self.status(True)
