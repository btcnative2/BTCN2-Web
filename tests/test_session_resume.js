const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('public/mining.js','utf8');
const storage=()=>{const m=new Map();return {getItem:k=>m.get(k)||null,setItem:(k,v)=>m.set(k,v),removeItem:k=>m.delete(k)}};
const persistent=storage();let status={authorized:true,log:[],running:true,mode:'asic_multi'};
function tab(grant=''){
 const sessionStorage=storage(),location={hash:'#Mining'+(grant?'?auth='+grant:''),pathname:'/',search:''};
 const ctx={URLSearchParams,local:true,window:{localStorage:persistent,sessionStorage},localStorage:persistent,sessionStorage,location,history:{replaceState(){}},dispatchEvent(){},Event:function(){},controls(){},text(){},render(s){if(!s.authorized)ctx.f.forgetToken()},request:async(path)=>{if(path==='session')return {token:'launcher-session'};if(status instanceof Error)throw status;return status}};
 const start=src.indexOf('const sessionKey=');const end=src.indexOf('function text(id,v)');ctx.e=()=>({value:''});ctx.f=vm.runInNewContext('let token="",busy=false,enabled=false,wantedThreads=1;'+src.slice(start,end)+'\n({authorize,restoreToken,setToken,forgetToken,authStatus,token:()=>token})',ctx);return ctx.f;
}
(async()=>{let a=tab('one-time');await a.authorize();assert.equal(a.token(),'launcher-session');let b=tab();await b.authorize();assert.equal(b.token(),'launcher-session');status=new Error('temporary network failure');let c=tab();await c.authorize();assert.equal(c.token(),'launcher-session');status={authorized:false,running:true};let d=tab();await d.authorize();assert.equal(d.token(),'');assert.equal(tab().restoreToken(),'');a.setToken('old');b.setToken('new');a.forgetToken();assert.equal(tab().restoreToken(),'new');assert.equal(b.authStatus({authorized:false,log:[]}),false);console.log('7 session resume checks passed (mock browser storage/API)')})().catch(e=>{console.error(e);process.exit(1)});
