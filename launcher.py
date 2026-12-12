import argparse, json, hashlib, secrets, sys, tempfile, threading, time, webbrowser
from pathlib import Path
from http.server import ThreadingHTTPServer
import server, updater, lifecycle, runtime_update
from release_identity import identity, IDENTITY, BUILD

ROOT=Path(__file__).resolve().parent

def current():return lifecycle.info(server.WEB_PORT)

def same_session(v,a):
    return bool(v and v.get('service')=='BTCN2-Web' and v.get('backend_version')==updater.VERSION and v.get('backend_build',0)==BUILD and v.get('lifecycle_api')==1 and not v.get('shutting_down') and v.get('mining_enabled') is a.enable_mining and (not (a.bundled or a.enable_mining) or (v.get('version')==updater.VERSION and v.get('build',0)==BUILD)))

def same_rpc(port,identity):
    try:return json.loads(lifecycle.record_path(port).read_text('utf-8')).get('rpc_identity')==identity
    except (OSError,ValueError):return False

def verify_runtime():
    """Check the frozen backend and bundled frontend without starting a mining session."""
    with ThreadingHTTPServer(('127.0.0.1', 0), server.Handler) as http:
        server.WEB_PORT = http.server_port
        thread = threading.Thread(target=http.serve_forever, daemon=True)
        thread.start()
        try:
            info = lifecycle.info(http.server_port)
            if not info or (info['backend_version'], info['backend_build']) != (updater.VERSION, BUILD):
                raise ValueError('Backend startup check failed')
            html = lifecycle.read_http(http.server_port, '/index.html')
            if html != (ROOT / 'public/index.html').read_bytes() or f'Web V{updater.VERSION} · Build {BUILD:03}'.encode() not in html:
                raise ValueError('Bundled frontend startup check failed')
            print(json.dumps({key: info[key] for key in ('version', 'build', 'backend_version', 'backend_build')}))
        finally:
            http.shutdown()
            thread.join()
    return 0

def main():
    p=argparse.ArgumentParser();p.add_argument('--offline',action='store_true');p.add_argument('--bundled',action='store_true');p.add_argument('--no-browser',action='store_true');p.add_argument('--enable-mining',action='store_true',default=True);p.add_argument('--read-only',dest='enable_mining',action='store_false');p.add_argument('--from-qt',action='store_true');p.add_argument('--rpc-port',type=int,default=server.PORT);p.add_argument('--cookie-file',type=Path,default=server.COOKIE);p.add_argument('--check-update',action='store_true');p.add_argument('--web-install-root',type=Path);p.add_argument('--verify-runtime', action='store_true');a=p.parse_args()
    if a.verify_runtime:return verify_runtime()
    if not 1<=a.rpc_port<=65535:p.error('Invalid RPC port')
    server.configure_rpc(a.rpc_port,a.cookie_file)
    if a.check_update:
        if not a.web_install_root:p.error('--web-install-root is required')
        try:
            with lifecycle.startup_lock(server.WEB_PORT):
                runtime_update.check(a.web_install_root, core_probe=lambda: server.rpc('getminingnetwork'))
            return 0
        except Exception as e:
            print('Web runtime update unavailable: '+str(e),flush=True);return 1
    rpc_identity=hashlib.sha256((str(a.rpc_port)+'\0'+str(a.cookie_file.resolve())).encode()).hexdigest()
    port=server.WEB_PORT
    def open_page(existing_version=None,existing_build=None):
        build=f'{existing_version or updater.VERSION}-b{BUILD if existing_build is None else existing_build}'
        url=f'http://127.0.0.1:{port}/?build={build}&launch={secrets.token_hex(8)}#'+('Mining' if a.enable_mining else 'Home')
        print('Opening local BTCN2 Web (mining requires explicit Start).',flush=True)
        if a.no_browser:return
        if a.enable_mining:
            r=json.loads(lifecycle.record_path(port).read_text('utf-8'))
            v=current()
            if not v or r.get('instance_id')!=v.get('instance_id') or r.get('rpc_identity')!=rpc_identity:raise lifecycle.LifecycleError('Launcher identity mismatch')
            grant=json.loads(lifecycle.read_http(port,'/api/lifecycle/grant',32768,{'X-BTCN2-Lifecycle-Token':r['token'],'Content-Type':'application/json'},b'{}'))['data']['grant']
            url+='?auth='+grant
        # Fragment is not sent to HTTP server. Do not print the secret URL.
        if not webbrowser.open(url):print('Browser could not open; launch again from Qt or Start.cmd.',flush=True)
    http=None;thread=None;tmp=None;instance=None
    try:
        with lifecycle.startup_lock(port):
            existing=current() if lifecycle.occupied(port) else None
            if same_session(existing,a) and same_rpc(port,rpc_identity):
                print('Current BTCN2 Web backend already running.',flush=True);open_page();return 0
            if existing and existing.get('service')=='BTCN2-Web' and existing.get('backend_version'):
                try:newer=identity(existing['backend_version'],existing.get('backend_build',0))>IDENTITY
                except ValueError:newer=True
                if newer:
                    if (existing.get('lifecycle_api')==1 and existing.get('mining_enabled') is a.enable_mining
                            and not existing.get('shutting_down') and same_rpc(port,rpc_identity)):
                        print('Newer BTCN2 Web backend already running; reopening it without downgrade.',flush=True)
                        open_page(existing['backend_version'],existing.get('backend_build',0));return 0
                    raise lifecycle.LifecycleError('A newer backend is already running; refusing downgrade.')
            # Reopen an active miner on the verified previous backend, not a second miner.
            # The user can stop it in that browser, then rerun this launcher to upgrade.
            def resume_active():
                v=current()
                if not (a.enable_mining and v and v.get('service')=='BTCN2-Web' and v.get('lifecycle_api')==1 and v.get('mining_enabled') is True and not v.get('shutting_down') and same_rpc(port,rpc_identity)):
                    return False
                if not isinstance(v.get('backend_version'),str):return False
                try:identity(v['backend_version'],v.get('backend_build',0))
                except ValueError:return False
                status=lifecycle.info(port,'/api/mining/status')
                if not status or status.get('running') is not True:return False
                print('Existing miner is active; reopening its authorized controls without interrupting it. Stop mining, then launch again to upgrade.',flush=True)
                open_page(v['backend_version'],v.get('backend_build',0));return True
            if existing and resume_active():return 0
            # Prepare new frontend before stopping the previous backend.
            tmp=tempfile.TemporaryDirectory(prefix='btcn2-web-')
            cache=lifecycle.state_dir()/'releases'
            try:version,files,message=updater.select(ROOT,cache,a.offline,a.bundled or a.enable_mining)
            except OSError:version,files,message=updater.VERSION,None,'Cache unavailable; bundled frontend'
            server.PUBLIC=ROOT/'public'
            if files is not None:
                for name,data in files.items():(Path(tmp.name)/name).write_bytes(data)
                server.PUBLIC=Path(tmp.name)
            if not (server.PUBLIC/'index.html').is_file():raise lifecycle.LifecycleError('New frontend missing; old backend left intact.')
            if lifecycle.occupied(port):
                print('Checking previous Web backend for safe replacement...',flush=True)
                try:lifecycle.takeover(port,existing)
                except lifecycle.LifecycleError:
                    if resume_active():return 0
                    raise
            http=ThreadingHTTPServer(('127.0.0.1',port),server.Handler)
            instance=secrets.token_hex(16);server.INSTANCE_ID=instance;server.LIFECYCLE_TOKEN=secrets.token_urlsafe(32);server.SHUTTING_DOWN=False
            server.FRONTEND_VERSION=version;server.FRONTEND_BUILD=BUILD if files is None else 0;server.UPDATE_STATUS=message
            if a.enable_mining: server.MINING.enable();print('Local mining controls enabled; automatic browser authorization.',flush=True)
            if a.enable_mining and server.PUBLISHER:server.PUBLISHER.start()
            lifecycle.register(port,{'instance_id':instance,'token':server.LIFECYCLE_TOKEN,'rpc_identity':rpc_identity})
            thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
            v=current()
            if not v or v.get('instance_id')!=instance or v.get('version')!=version or v.get('backend_version')!=updater.VERSION or v.get('backend_build')!=BUILD:raise lifecycle.LifecycleError('New backend identity check failed.')
            # Confirm the actual HTTP HTML equals the newly selected frontend.
            if lifecycle.read_http(port,'/index.html')!=(server.PUBLIC/'index.html').read_bytes():raise lifecycle.LifecycleError('New frontend verification failed.')
            print(f'BTCN2 Web {version} | Backend {updater.VERSION} build {BUILD} | {message}',flush=True)
            print('NEW BACKEND VERIFIED',flush=True);open_page()
        while thread.is_alive():thread.join(.5)
        return 0
    except KeyboardInterrupt:return 0
    except (OSError,lifecycle.LifecycleError,ValueError) as e:
        print('BTCN2 Web startup stopped: '+str(e),flush=True);return 1
    finally:
        if http:
            if thread and thread.is_alive():http.shutdown();thread.join()
            http.server_close()
            server.MINING.stop()
            if server.PUBLISHER:server.PUBLISHER.close()
            if server.MINING.cpu_thread and server.MINING.cpu_thread.is_alive():
                print('Waiting for CPU worker and any in-flight RPC to finish...',flush=True);server.MINING.cpu_thread.join()
        if instance:
            try:
                with lifecycle.startup_lock(port): lifecycle.unregister(port,instance)
            except (OSError,lifecycle.LifecycleError): pass
        if tmp:tmp.cleanup()
if __name__=='__main__':
    import multiprocessing
    multiprocessing.freeze_support()
    sys.exit(main())
