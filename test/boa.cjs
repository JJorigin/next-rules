// Match the Boa engine used by Clash Verge Rev. No client profile is read.
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const code = fs.readFileSync('next-rules.js','utf8');
const engine = path.resolve('.cache/boa.exe');
const fixture = path.resolve('.cache/boa-profile.js');
const ctx = vm.createContext({});
vm.runInContext(code,ctx);
const clients = {
  dns:{enable:true,'enhanced-mode':'fake-ip',nameserver:['https://resolver.invalid/dns-query']},
  ipv6:false,tun:{enable:false,'strict-route':true},'mixed-port':7777,
  'proxy-groups':[{name:'PROXY',type:'select',proxies:['Test A','DIRECT']}],
  proxies:[{name:'Test A',type:'vless'},{name:'Test B',type:'socks5'},{name:'剩余流量：0',type:'socks5'}]
};
const normalize = value => JSON.parse(JSON.stringify(value));
const expected = normalize(ctx.main(structuredClone(clients)));
const inputs = [clients,expected,{...clients,proxies:[],'proxy-providers':{demo:{type:'file',path:'./demo'}}}];
const previous=structuredClone(clients);
const key = "next-rules-ai-domain";
previous["rule-providers"]={...require("./fixtures/subscriptions.json").legacyProvider,
                             [key]:require("./fixtures/subscriptions.json").collision};
previous['rule-providers'].other = {type:'inline',behavior:'domain',payload:['example.invalid']};
previous.dns['nameserver-policy'] = {['rule-set:other,'+key]:['system']};
inputs.push(previous);
for(const cfg of inputs){
  fs.writeFileSync(fixture,'globalThis.__verge_config__ = '+JSON.stringify(cfg)+';\ntry {\n'+code+
    '\nconsole.log(JSON.stringify(main(globalThis.__verge_config__, "demo")));\n} catch (e) {throw e;}\n');
  const result = JSON.parse(execFileSync(engine,[fixture],{timeout:5000,encoding:'utf8',windowsHide:true}));
  const want = normalize(ctx.main(structuredClone(cfg)));
  assert.deepEqual(result,want);
  for(const key of ['dns','ipv6','tun','mixed-port','proxies','proxy-providers']) assert.deepEqual(result[key],cfg[key],key);
  if(cfg===previous) {
    assert.deepEqual(result['rule-providers'][key],previous['rule-providers'][key]);
    assert.ok(result['rule-providers'][key+'-2']);
  }
  if(cfg===expected)assert.deepEqual(result,expected);
}
console.log('Boa 0.22 / Node profile and network settings checks passed');
