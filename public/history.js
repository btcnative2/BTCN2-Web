/* Dedicated history and network modules. All remote strings are textContent. */
(()=>{
 const $=id=>document.getElementById(id), el=(tag,text,cls)=>{let e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e};
 const num=v=>v==null?'—':Number(v).toLocaleString('en-US'), amount=v=>v==null?'—':(Number(v)/1e8).toLocaleString('en-US',{maximumFractionDigits:8})+' BTCN2';
 let offset=0,recipient='',seq=0,busy=false;
 function table(id,headers,rows){let t=el('table',null,'ex-table'),h=el('thead'),tr=el('tr');for(let name of headers)tr.append(el('th',name));h.append(tr);t.append(h);let b=el('tbody');for(let row of rows){let tr=el('tr');for(let v of row){let c=el('td');if(v instanceof Node)c.append(v);else c.textContent=v??'—';tr.append(c)}b.append(tr)}t.append(b);let wrap=el('div',null,'table-scroll');wrap.append(t);$(id).replaceChildren(wrap);if(!rows.length)$(id).append(el('p','No matching records yet.','muted'))}
 function button(label,fn){let b=el('button',label,'link-button');b.type='button';b.onclick=fn;return b}
 function metric(id,items){$(id).replaceChildren(...items.map(([k,v])=>{let d=el('div',null,'card');d.append(el('small',k),el('div',v,'metric'));return d}))}
 function select(a){recipient=a;offset=0;$('mhAddress').value=a;refresh(true)}
 function blockLink(r){let a=button('#'+num(r.height),()=>{location.hash='Explorer';$('kind').value='block';$('kind').dispatchEvent(new Event('change'));$('query').value=r.hash;$('lookup').requestSubmit()});a.title=r.hash;return a}
 async function refresh(force=false){if($('MiningHistory').hidden||busy&&!force)return;busy=true;let token=++seq;try{let d=await BTCN2Transport.api('mining-history?period='+$('mhPeriod').value+'&offset='+offset+'&q='+encodeURIComponent(recipient));if(token!==seq)return;let c=d.coverage,counts=d.counts;
 $('mhStatus').textContent=d.error||(!d.checked_at?'Starting index…':'Indexed snapshot · '+new Date(d.checked_at*1000).toLocaleTimeString());
 $('mhCoverage').textContent=`Indexed ${num(c.indexed)} blocks (${num(c.oldest)}–${num(c.newest)}) of ${d.tip==null?'unknown':num(d.tip+1)}. ${c.oldest===0&&c.newest===d.tip&&!d.error?'Complete at last check.':'Partial index; results may change as indexing continues.'} ${d.error||d.checking?'Stored snapshot; active membership subject to ongoing verification.':''}`;
 metric('mhMetrics',[['Indexed period blocks',num(counts.blocks)],['Known payout addresses',num(counts.recipients)],['Multiple payouts',num(counts.multiple)],['Unidentified payouts',num(counts.unknown)]]);
 table('mhLeaders',['Rank','Reward address','Blocks','Coinbase amount'],d.leaderboard.map((r,i)=>[i+1,button(r.recipient,()=>select(r.recipient)),num(r.blocks),amount(r.base_units)]));
 $('mhProfile').textContent=d.profile?`${d.recipient} · ${num(d.profile.blocks)} blocks · ${amount(d.profile.base_units)} (single-address payouts only)`:'All indexed blocks. Select an address to view its profile.';
 table('mhRows',['Block','Time','Reward recipient(s)','Coinbase amount'],d.rows.map(r=>[blockLink(r),new Date(r.stamp*1000).toLocaleString(),r.outputs.map(o=>o.address).join(' · ')||'Unknown / no address',amount(r.total)]));
 $('mhPrev').disabled=!offset;$('mhNext').disabled=!d.has_more;$('mhPage').textContent=`Rows ${d.rows.length?offset+1:0}–${offset+d.rows.length}`;
 }catch(e){if(token===seq)$('mhStatus').textContent='History unavailable · '+e.message+' · displayed data may be stale'}finally{if(token===seq)busy=false}}
 $('mhPeriod').onchange=()=>{offset=0;refresh(true)};$('mhRefresh').onclick=()=>refresh(true);$('mhProfileForm').onsubmit=e=>{e.preventDefault();select($('mhAddress').value.trim())};$('mhClear').onclick=()=>select('');$('mhPrev').onclick=()=>{offset=Math.max(0,offset-50);refresh(true)};$('mhNext').onclick=()=>{offset+=50;refresh(true)};
 addEventListener('hashchange',()=>refresh());addEventListener('btcn2-source-change',()=>{seq++;busy=false;offset=0;for(let id of ['mhMetrics','mhLeaders','mhRows'])$(id).replaceChildren();$('mhStatus').textContent='Data source changed';});setInterval(()=>refresh(),10000);refresh();
})();
