const fs = require('fs');
const vm = require('vm');
const assert = require('assert');

const source = fs.readFileSync('public/mining.js', 'utf8');
const elements = new Map();
const get = id => {
  if (!elements.has(id)) elements.set(id, {value: '1', style: {}, hidden: false, disabled: false});
  return elements.get(id);
};
const context = {
  document: {getElementById: get},
  BTCN2Transport: {local: true},
  text: (id, value) => { get(id).textContent = value; },
  assert,
};
const head = source.slice(0, source.indexOf('const sessionKey='));
vm.runInNewContext(head + `
enabled=true;capKnown=true;maxThreads=8;
setThreadValue(6);wantedRx=5;balanceUI();
assert.equal(e('mineThreadValue').textContent,'6 / 8');
assert.equal(e('mineBalanceValue').textContent,'5 RX / 1 SHA');
assert.equal(e('mineBalance').value,'0');
wantedRx=2;balanceUI();
assert.equal(e('mineBalanceValue').textContent,'2 RX / 4 SHA');
assert.equal(e('mineBalance').value,'3');
setThreadValue(1);
assert.equal(e('mineBalanceValue').textContent,'1 shared · sequential');
assert.equal(e('mineBalance').disabled,true);
setThreadValue(100);
assert.equal(e('mineThreads').value,'8');
hybridOn=false;balanceUI();
assert.equal(e('mineBalancePanel').hidden,true);
})();`, context);
console.log('7 hybrid slider checks passed');
