const fs=require('fs'),vm=require('vm'),assert=require('assert');
const s=fs.readFileSync('public/transport.js','utf8').split('/* Public mode')[0];
const f=vm.runInNewContext(s+'\nBTCN2Format');
for(const [n,v] of [[0,'0 H/s'],[850,'850 H/s'],[12500,'12.5 kH/s'],[839924,'839.92 kH/s'],[5e6,'5 MH/s'],[5e9,'5 GH/s'],[18362081461,'18.36 GH/s'],[104e12,'104 TH/s'],[1.5e15,'1.5 PH/s'],[1e18,'1 EH/s'],[999999,'1 MH/s'],[null,'—'],[undefined,'—'],[Infinity,'—'],[-1,'—']]) assert.strictEqual(f.hash(n),v);
for(const [n,v] of [[67.58362874637447,'67.58'],[1500,'1.5 K'],[5250000,'5.25 M'],[8500000000,'8.5 G'],[125e12,'125 T'],[0.00012,'1.20e-4'],[null,'—']])assert.strictEqual(f.difficulty(n),v);
assert.strictEqual(f.raw(67.58362874637447),'67.58362874637447');
console.log('23 formatting checks passed');
