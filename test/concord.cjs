// Exercise the public FlClash 0.9.6 desktop protocol with an ephemeral local session.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const {randomBytes, createHmac, createHash, timingSafeEqual} = require('node:crypto');
const resources = path.resolve('.cache/resources');
const binary = require(path.join(resources, 'manifest.json')).cores.concord;
const exe = path.join(resources, binary.file);
assert.equal(createHash('sha256').update(fs.readFileSync(exe)).digest('hex'), binary.sha256);
const home = fs.mkdtempSync(path.resolve('.cache/concord-'));
const h = require('./harness.cjs')({flavor: 'verge', exe, home});
const token = randomBytes(16).toString('hex');
const pipe = '\\\\.\\pipe\\nr-test-' + randomBytes(16).toString('hex');
let peer, nonce, ready, sequence = 0;
const pending = new Map();
const handshake = new Promise(resolve => {ready = resolve;});
const ours = randomBytes(16);
function proof(role) {
  return createHmac('sha256',token).update('concord-ipc/1').update(Buffer.from([role])).update(nonce).update(ours).digest();
}
function send(data) {
  const header = Buffer.alloc(4);
  header.writeUInt32LE(data.length);
  peer.write(Buffer.concat([header,data]));
}
function call(method,params) {
  const id = ++sequence;
  return new Promise((resolve,reject) => {
    const timer = setTimeout(() => reject(Error(method+' timeout')),12000);
    pending.set(id,response => {
      clearTimeout(timer);
      if (response.error) reject(Error(method+' '+JSON.stringify(response.error)));
      else resolve(response.result);
    });
    send(Buffer.from(JSON.stringify({jsonrpc:'2.0',id,method,params})));
  });
}
async function run() {
  const server = net.createServer(socket => {
    peer = socket;
    let buffer = Buffer.alloc(0), authenticated = false;
    socket.on('data',chunk => {
      buffer = Buffer.concat([buffer,chunk]);
      while (buffer.length >= 4 && buffer.length >= 4 + buffer.readUInt32LE()) {
        const frame = buffer.subarray(4,4+buffer.readUInt32LE());
        buffer = buffer.subarray(4+frame.length);
        if (!nonce) {
          assert.equal(frame.length,16);
          nonce = frame;
          send(Buffer.concat([ours,proof(2)]));
        } else if (!authenticated) {
          assert.ok(timingSafeEqual(frame,proof(1)));
          authenticated = true;
          ready();
        } else {
          const response = JSON.parse(frame.toString());
          pending.get(response.id)?.(response);
          pending.delete(response.id);
        }
      }
    });
  });
  await new Promise(resolve=>server.listen(pipe,resolve));
  h.closers.push(()=>{peer?.destroy();server.close();});
  const child = h.start([pipe],'pipe');
  child.stdin.end(token+'\n');
  let timeout;
  try {
    await Promise.race([handshake, new Promise((_,reject)=>{
      timeout = setTimeout(()=>reject(Error('session timeout')),10000);
      child.once('exit',()=>reject(Error('session closed')));
    })]);
  } finally {
    clearTimeout(timeout);
  }
  await call('core.hello',{protocol:{min:1,max:1},client:{name:'flclash',version:'0.9.6'}});
  await call('core.init',{home});
  const groups = require('../tools/v2-policy.cjs').group;
  const providers = require('../v2/data/source-cache.json').providers;
  const mode = process.argv[2] || 'panel';
  const empty = mode === 'empty';
  const cold = mode === 'cold';
  const config = JSON.parse(fs.readFileSync(path.resolve('.cache/fragment.json')));
  if (mode === 'panel') {
    const merged = path.join(home,'panel.json');
    require('node:child_process').execFileSync(path.resolve('.cache/panel-merge.exe'), [path.resolve('.cache/fragment.json'),merged]);
    const panel = JSON.parse(fs.readFileSync(merged));
    for (const key of ['rules','rule-providers','proxy-groups']) config[key] = panel[key];
  }
  for (const name of ['geosite.dat','Country.mmdb','ASN.mmdb','geoip.metadb']) {
    fs.copyFileSync(path.join(resources,name),path.join(home,name));
  }
  const labels = ['default','ai','google','youtube','media','mediaAsia','crypto','telegram','direct','microsoft','software','apple'];
  config.proxies = [];
  for (const label of labels) {
    const endpoint = await h.fakeOutbound(label);
    config.proxies.push({type:'socks5',name:'Mock '+label,server:h.host,port:endpoint.port,udp:true});
  }
  if (mode === 'panel') {
    config['proxy-groups'].find(g=>g.name==='PROXY').proxies = [...config.proxies.map(n=>n.name),'DIRECT'];
  } else {
    const meta = {...config.proxies[0],name:'剩余流量：0'};
    const result = require('./mmwx.cjs')(empty ? [meta] : [...config.proxies,meta]);
    Object.assign(config,result,{proxies:result.proxies || []});
  }
  for (const [name,item] of Object.entries(config['rule-providers'])) {
    if (item.type !== 'http') continue;
    if (cold) {
      item.url = 'http://' + h.host + ':1/' + name;
      item.path = path.join(home, name + '.' + item.format);
      delete item.proxy;
      continue;
    }
    const file = path.join(home,name+'.'+item.format);
    if (item.format === 'mrs') fs.copyFileSync(path.join(resources,'telegram.mrs'),file);
    else {
      const relative = new URL(item.url).pathname.split('/main/')[1];
      assert.ok(relative.startsWith('rules/') && !relative.includes('..'));
      fs.copyFileSync(path.resolve(relative),file);
    }
    config['rule-providers'][name] = {type:'file',format:item.format,behavior:item.behavior,path:file};
  }
  const port = await h.reserveMixed();
  const health = 'http://'+h.host+':1/';
  if (!empty) config['proxy-groups'].find(g=>g.type==='url-test').url = health;
  if (!empty) config.rules = config.rules.map(rule=>rule.replace(/,DIRECT(?=,|$)/g,',Mock direct'));
  const dnsPort = await h.reserve(h.udpServer,'bind');
  const upstream = h.udpServer();
  const upstreamPort = await h.bind(upstream,'bind');
  h.closers.push(()=>h.close(upstream));
  let queries = 0;
  upstream.on('message',()=>queries++);
  const dns = {
    enable:true, listen:h.host+':'+dnsPort, 'enhanced-mode':'fake-ip',
    'fake-ip-range':'198.18.0.1/16', nameserver:[h.host+':'+upstreamPort],
    'default-nameserver':[h.host+':'+upstreamPort]
  };
  const overlay = {'mixed-port':port,mode:'rule',tun:{enable:false},dns,'allow-lan':false};
  const file = path.join(home,'profile.yaml');
  fs.writeFileSync(file,JSON.stringify(config));
  const inspection = await call('profile.inspect',{profile:{path:file}});
  // FlClash takes the provider definitions from profile.inspect and
  // confines their paths before passing them back to config.apply.
  assert.deepEqual(Object.keys(inspection.config['rule-providers']).sort(),Object.keys(config['rule-providers']).sort());
  overlay['rule-providers'] = inspection.config?.['rule-providers'];
  const result = await call('config.apply',{profile:{path:file},overlay,selection:{},options:{testUrl:health,skipCertVerify:false}});
  for (const w of result.warnings ?? []) {
    // Concord uses the Telegram MRS path/URL directly instead of Mihomo's optional bundle.
    assert.ok(cold && w.level === 'info' && w.code === 'not_applied' &&
      w.path === 'rule-providers.next-rules-v2-telegram-ip.path-in-bundle', JSON.stringify(w));
  }
  await call('engine.start');
  if (empty) {
    const state = await call('proxy.groups');
    const entries = Object.fromEntries(state.groups.map(g=>[g.name,g]));
    for (const [key,name] of Object.entries(groups)) {
      if (key==='ads'||key==='auto') continue;
      assert.equal(entries[name].now,key==='youtube'?groups.google:'REJECT',key);
    }
    await call('engine.stop');
    console.log('Concord V3 empty selection passed');
    return;
  }
  for (const label of labels.filter(label=>label!=='direct')) {
    await call('proxy.select',{group:groups[label],proxy:'Mock '+label});
  }
  for (let attempt = 0; attempt < 50; attempt++) {
    const loaded = (await call('provider.list')).providers;
    const sizes = new Map(loaded.map(p=>[p.name,p.count]));
    if (loaded.length && Object.entries(providers).every(([id,entry])=>{
      const key = 'next-rules-v2-'+id;
      return sizes.get(key) === (cold ? (config['rule-providers'][key].payload?.length || 0) : entry.payload.length);
    })) break;
    await h.wait(100);
  }
  const counts = new Map((await call('provider.list')).providers.map(p=>[p.name,p.count]));
  for (const [id,entry] of Object.entries(providers)) {
    const key = 'next-rules-v2-'+id;
    assert.equal(counts.get(key),cold ? (config['rule-providers'][key].payload?.length || 0) : entry.payload.length,id);
  }
  const cases = {'www.itv.com':'media','www.channel4.com':'media','www.hulu.jp':'mediaAsia',
    'www.fubo.tv':'media','video.friday.tw':'mediaAsia','firefly.adobe.com':'ai','www.linetv.tw':'mediaAsia','www.crunchyroll.com':'media',
    'www.qoder.com':'ai','api.x.ai':'ai','www.bitmart.com':'crypto','context7.com':'ai','openrouter.ai':'ai','location.microsoft.com':'microsoft',
    'abc-dsn.algolia.net':'default','www.kimi.ai':'direct','www.trae.cn':'direct','www.baidu.com':'direct','chatgpt.com':'ai','www.youtube.com':'youtube',
    'accounts.google.com':'google','api.binance.com':'crypto','aicoinstorge.com':'crypto','www.ku6.com':'direct','grokusercontent.com':'ai','www.netflix.com':'media',
    'www.viu.com':'mediaAsia','telegram.org':'telegram','www.tiktok.com':'default'};
  for (const [target,wanted] of Object.entries(cases)) {
    assert.equal(await h.requestThrough(port,target),wanted,target);
  }
  const fakeAnswer = require('./fake-answer.cjs');
  for (const [name,expected] of [['nr-unlisted-probe.example.org','default'],['www.baidu.com','direct'],['api.openai.com','ai']]) {
    const address = await fakeAnswer(h,dnsPort,name);
    assert.equal(await h.requestThrough(port,address),expected,name);
  }
  assert.equal(queries,0,'extra DNS queries during routing');
  console.log('Concord routing passed');
  await call('engine.stop');
}
run().catch(e=>{console.error(e.message,h.logs().slice(-500));process.exitCode=1;}).finally(()=>h.cleanup());
