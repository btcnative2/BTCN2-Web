const fs=require('fs'),vm=require('vm'),assert=require('assert');
const src=fs.readFileSync('public/mining.js','utf8');
function element(){return {textContent:'',style:{},children:[],classList:{toggle(k,v){this[k]=v}},append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v}}}
const els={};const e=id=>els[id]??=element();const ctx={e,text:(id,v)=>e(id).textContent=v,hash:v=>String(v)+' H/s',document:{createElement:element}};
const render=vm.runInNewContext(src.slice(src.indexOf('const ticketLabels='),src.indexOf('function renderAsic(s)'))+'\nrenderTicketCapacity',ctx);
const d=(name,j,w,o,status,state='job',hps=null)=>({name,device_hps:hps,ticket_capacity:{job_seconds:j,ticket_wait_seconds:w,other_seconds:o,sample_seconds:j+w+o,coverage_pct:100*j/(j+w+o),status,state,history:Array.from({length:6},()=>({job:j/6,waiting_ticket:w/6,other:o/6}))}});
render([]);assert.equal(e('ticketCoverage').textContent,'N/A');assert.match(e('ticketAlert').textContent,/Waiting for authorized/);
render([d('asic01',36,24,0,'insufficient','waiting_ticket',100e12),d('asic02',60,0,0,'optimal','job',null)]);assert.equal(e('ticketCoverage').textContent,'80%');assert.equal(e('ticketOnly').textContent,'80%');assert.match(e('ticketAlert').textContent,/asic01/);assert.equal(e('ticketAlert').classList['ticket-warning'],true);assert.match(e('ticketEffective').textContent,/60000000000000 H\/s/);assert.equal(e('ticketHistory').children.length,6);
render([d('asic02',30,0,30,'node_paused','node_paused')]);assert.equal(e('ticketCoverage').textContent,'50%');assert.equal(e('ticketOnly').textContent,'100%');assert.match(e('ticketAlert').textContent,/Other pauses/);assert.equal(e('ticketAlert').classList['ticket-warning'],false);assert.equal(e('ticketEffective').textContent,'N/A');
console.log('13 ticket UI checks passed (mock DOM)');
