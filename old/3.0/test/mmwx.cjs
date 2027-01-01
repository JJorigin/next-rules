const assert = require('node:assert/strict');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const {group} = require('../tools/v2-policy.cjs');
const source = require('../.cache/fragment.json');

module.exports = function render(nodes) {
  const proc = spawnSync(path.resolve('.cache/mmwx-render.exe'),[path.resolve('next-rules.yaml')],{
    encoding:'utf8', input:JSON.stringify(nodes), windowsHide:true, timeout:15000
  });
  assert.equal(proc.status,0,proc.stderr);
  assert.doesNotMatch(proc.stderr,/RE2 编译失败/);
  const cfg = JSON.parse(proc.stdout);
  assert.deepEqual(cfg.rules,source.rules);
  assert.deepEqual(cfg['rule-providers'],source['rule-providers']);
  for (const key of ['dns','tun','ipv6']) assert.ok(!Object.hasOwn(cfg,key));
  const groups = Object.fromEntries(cfg['proxy-groups'].map(g=>[g.name,g.proxies]));
  assert.deepEqual(groups[group.ads],['REJECT','DIRECT']);
  const valid = nodes.filter(n=>n.type==='socks5'&&!['traffic: 12','剩余流量：0'].includes(n.name));
  for (const [key,name] of Object.entries(group)) {
    if(key==='ads') continue;
    const members = groups[name] || [];
    for (const n of valid) assert.ok(members.includes(n.name),key+' lost a node');
    for (const meta of ['traffic: 12','剩余流量：0']) assert.ok(!members.includes(meta));
    if (!valid.length && key!=='auto') {
      assert.equal(members[0],key==='youtube'?group.google:'REJECT');
    }
  }
  return cfg;
};
