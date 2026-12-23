/* Display only; never use rounded values for calculations or RPC. */
const BTCN2Format=(()=>{
 const raw=v=>v==null||typeof v==='boolean'||v===''||!Number.isFinite(Number(v))?'—':String(v);
 function compact(v,hash=false){
   if(raw(v)==='—'||Number(v)<0)return '—';
   let n=Number(v), i=0;const units=hash?['H/s','kH/s','MH/s','GH/s','TH/s','PH/s','EH/s','ZH/s','YH/s']:['','K','M','G','T','P','E','Z','Y'];
   while(n>=1000&&i<units.length-1){n/=1000;i++}
   if(n>=999.995&&i<units.length-1){n/=1000;i++}
   const text=n>0&&n<.01?n.toExponential(2):n.toLocaleString('en-US',{maximumFractionDigits:2,useGrouping:false});
   return text+(units[i]?' '+units[i]:'');
 }
 return {hash:v=>compact(v,true),difficulty:v=>compact(v),raw};
})();
/* Public mode never contacts local RPC or arbitrary user-provided URLs. */
const BTCN2Transport=(()=>{
 const local=['127.0.0.1','localhost'].includes(location.hostname)&&location.protocol==='http:';
 let active=null, cfg=null, check=null;
 function label(text){const e=document.getElementById('sourceState');if(e)e.textContent=text;}
 async function json(url,timeout=7000){const c=new AbortController(), timer=setTimeout(()=>c.abort(),timeout);try{const r=await fetch(url,{signal:c.signal,cache:'no-store',credentials:'omit',redirect:'error'});const j=await r.json();if(!r.ok)throw Error(j.error||'Data unavailable');return j;}finally{clearTimeout(timer)}}
 async function config(){if(!cfg){let j=await json(new URL('gateways.json',location.href));if(j.api_version!==1||!Array.isArray(j.gateways))throw Error('Invalid gateway list');cfg=j;}return cfg;}
 function valid(x){try{const u=new URL(x);return u.protocol==='https:'&&!u.username&&!u.password&&u.port===''&&u.pathname==='/'&&!u.search&&!u.hash&&!/^(localhost|127\.|10\.|192\.168\.|169\.254\.|172\.(1[6-9]|2[0-9]|3[01])\.|\[)/i.test(u.hostname)&&/[a-z]/i.test(u.hostname)&&u.hostname.includes('.')?u.origin:null}catch{return null}}
 async function select(exclude){if(check)return check;check=(async()=>{const c=await config();if(!/^[a-f0-9]{64}$/i.test(c.genesis||''))throw Error('Public gateways not configured');for(const url of c.gateways.slice(0,8).map(valid).filter(Boolean)){if(url===exclude)continue;try{const v=(await json(url+'/api/version',4000)).data;if(v.service!=='BTCN2-Public-Gateway'||v.api_version!==1||v.genesis!==c.genesis||v.chain!=='main')continue;if(active!==url){active=url;dispatchEvent(new CustomEvent('btcn2-source-change'));}label('Public gateway · '+new URL(url).hostname+' · data not independently verified');return url}catch{}}throw Error('No compatible public gateway online')})();try{return await check}finally{check=null}}
 async function api(path){if(local){label('Local node · '+location.host);return (await json(new URL('api/'+path,location.href),20000)).data}if(path==='version')return {version:'0.9.6',build:13,update_status:'Public web · Cloudflare'};if(path==='releases')throw Error('Use official release link');try{const url=active||await select();try{return (await json(url+'/api/'+path,12000)).data}catch(e){if(!/^(status|live)$/.test(path))throw e;let h=null;try{h=(await json(url+"/api/health",7000)).data}catch{}if(h&&h.ready===false){const n=Number.isSafeInteger(h.height)?" · block "+h.height:"";const c=h.checks||{};const reasons=[c.chain_synced===false?"chain sync pending":"",c.randomx_verified===false?"RandomX audit pending":"",c.tip_fresh===false?"tip not fresh":""].filter(Boolean).join(" · ");throw Error("Gateway online"+n+" · blockchain not ready"+(reasons?" · "+reasons:""));}active=null;const next=await select(url);return (await json(next+'/api/'+path,12000)).data}}catch(e){label('Public mode · '+e.message);throw e}}
 if(local&&'serviceWorker'in navigator){navigator.serviceWorker.getRegistrations().then(rs=>Promise.all(rs.filter(r=>r.scope===location.origin+'/'&&[r.active,r.waiting,r.installing].some(w=>w&&new URL(w.scriptURL).pathname==='/sw.js')).map(r=>r.unregister()))).catch(()=>{});if('caches'in window)caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('btcn2-shell-')).map(k=>caches.delete(k)))).catch(()=>{});}
 if(!local){label('Public mode · checking gateways');if(location.protocol==='https:'&&'serviceWorker'in navigator)navigator.serviceWorker.register('./sw.js').catch(()=>{});}
 return {api,local};
})();
