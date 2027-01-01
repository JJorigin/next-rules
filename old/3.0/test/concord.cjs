// Exercise the public FlClash 0.9.6 and 0.9.7 desktop protocol with an ephemeral local session.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const {randomBytes, createHmac, createHash, timingSafeEqual} = require('node:crypto');
const resources = path.resolve('.cache/resources');
const latest = !process.argv.includes('--legacy');
const binary = require(path.join(resources, 'manifest.json')).cores[latest ? 'concord97' : 'concord'];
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
  await call('core.hello',{protocol:{min:1,max:1},client:{name:'flclash',version:latest ? '0.9.7':'0.9.6'}});
  await call('core.init',{home});
  const groups = require('../tools/v2-policy.cjs').group;
  const providers = require('../tools/provider-data.cjs').providers;
  const mode = process.argv[2] || 'panel';
  const empty = mode === 'empty';
  const cold = mode === 'cold' || mode === 'offline';
  const download=mode==='download';
  const attempted = new Set(), files = new Map();
  let unavailable;
  if (mode === 'cold' || download) {
    const server = require('node:http').createServer((req,res)=>{
      const key=req.url.slice(1);
      attempted.add(key);
      if (download && files.has(key)) {
        res.writeHead(200,{Connection:'close'});res.end(files.get(key));return;
      }
      res.writeHead(503,{Connection:'close'});res.end();
    });
    unavailable = await h.bind(server,'listen');
    h.closers.push(()=>h.close(server));
  } else if (mode === 'offline') {
    unavailable = await h.reserve(()=>net.createServer(),'listen');
  }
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
    if (cold || download) {
      const relative = new URL(item.url).pathname.split('/main/')[1];
      assert.ok(relative.startsWith('rules/') && !relative.includes('..'));
      files.set(name,fs.readFileSync(path.resolve(relative)));
      item.url = 'http://' + h.host + ':' + unavailable + '/' + name;
      item.path = path.join(home, name + '.' + item.format);
      // Only the test fixture must bypass the fake DIRECT routing sink. Otherwise
      // its HTTP 200 body "direct" becomes a valid one-line domain provider.
      item.proxy = 'DIRECT';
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
  const upstream = h.udpServer();
  const upstreamPort = await h.bind(upstream,'bind');
  h.closers.push(()=>h.close(upstream));
  // Reserve both protocols after the upstream socket is bound. Concord can
  // initialize DNS after its first batch of refused network connections.
  let dnsPort;
  do {dnsPort=await h.reserveMixed();} while(dnsPort===port || dnsPort===unavailable);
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
  let result;
  if (latest) {
    const compose={source:{path:file,inbounds:false,system:false},patch:Object.entries(overlay).map(([key,value])=>({op:'replace',path:'/'+key,value}))};
    const host={externalController:'',secret:'',externalControllerCors:{allowOrigins:[],allowPrivateNetwork:false},hostCredential:''};
    result=await call('config.apply',{source:{compose:{compose,selection:{},options:{testUrl:health,skipCertVerify:false,delayTestTimeout:0,mitmCapture:false},host,tailscaleInbound:{tcp:[],udp:[]}}}});
    if (result.compose?.rejected) throw Error('compose rejected '+JSON.stringify(result.compose).slice(0,280));
  } else {
    overlay['rule-providers'] = inspection.config['rule-providers'];
    result = await call('config.apply',{profile:{path:file},overlay,selection:{},options:{testUrl:health,skipCertVerify:false}});
  }
  assert.deepEqual(result.warnings ?? [], []);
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
  // Strict counts for empty, seeded and downloaded lists on both Concord versions.
  const entries=Object.entries(providers).map(([id,entry])=>{
    const key='next-rules-v2-'+id;
    const provider=config['rule-providers'][key];
    const expected=cold ? (provider.payload?.length ?? 0) : entry.payload.length;
    return {key,expected,provider};
  });
  let counts;
  for(let attempt=0;attempt<100;attempt++){
    counts=new Map((await call('provider.list')).providers.map(p=>[p.name,p.count]));
    if(entries.every(item=>item.expected===counts.get(item.key) &&
        ((mode!=='cold'&&!download)||attempted.has(item.key)))) break;
    await h.wait(100);
  }
  for(const item of entries){
    const count=counts.get(item.key);
    assert.ok(count===item.expected,item.key+' invalid size '+count+' expected '+item.expected);
    if(mode==='cold'||download) assert.ok(attempted.has(item.key),'missing HTTP attempt '+item.key);
    if(cold) assert.ok(!fs.existsSync(item.provider.path),'failed response cached '+item.key);
    if(download) assert.ok(fs.readFileSync(item.provider.path).equals(files.get(item.key)),'download mismatch '+item.key);
  }
  if (mode==='cold'||download) console.log('Observed HTTP downloads',mode,attempted.size);
  const cases = {'www.itv.com':'media','www.channel4.com':'media','www.hulu.jp':'mediaAsia',
    'www.fubo.tv':'media','video.friday.tw':'mediaAsia','firefly.adobe.com':'ai','www.linetv.tw':'mediaAsia','www.crunchyroll.com':'media',
    'www.qoder.com':'ai','api.x.ai':'ai','www.bitmart.com':'crypto','context7.com':'ai','openrouter.ai':'ai','location.microsoft.com':'microsoft',
    'abc-dsn.algolia.net':'default','www.kimi.ai':'direct','www.trae.cn':'direct','www.baidu.com':'direct','chatgpt.com':'ai','www.youtube.com':'youtube',
    'accounts.google.com':'google','api.binance.com':'crypto','aicoinstorge.com':'crypto','www.ku6.com':'direct','grokusercontent.com':'ai','www.netflix.com':'media',
    'lovart.ai':'ai','js.stripe.com':'default','lh3.googleusercontent.com':'google','www.viu.com':'mediaAsia','telegram.org':'telegram','www.tiktok.com':'default'};
  cases['test-unclassified.example.org']='default';
  // These hosts match only the downloaded software list. Test the absence of a
  // match when offline, and an actual positive match when the list is loaded.
  Object.assign(cases, {'discord.com':cold?'default':'software','www.epicgames.com':cold?'default':'software'});
  for (const [target,wanted] of Object.entries(cases)) {
    assert.equal(await h.requestThrough(port,target),wanted,target);
  }
  let udpBound=false;
  const started=Date.now();
  while(Date.now()-started<20000 && child.exitCode===null) {
    const seen=require('node:child_process').execFileSync('netstat.exe',['-ano','-p','udp'],{encoding:'utf8',windowsHide:true}).split(/\r?\n/).some(x=>x.trim().endsWith(' '+child.pid)&&x.includes(':'+dnsPort+' '));
    if(seen){udpBound=true;break;}
    await h.wait(150);
  }
  assert(udpBound,'isolated DNS not bound before deadline');
  console.log('Isolated DNS wait in ms',Date.now()-started);
  const fakeAnswer = require('./fake-answer.cjs');
  for (const [name,expected] of [['nr-unlisted-probe.example.org','default'],['www.baidu.com','direct'],['api.openai.com','ai']]) {
    const address = await fakeAnswer(h,dnsPort,name);
    assert.equal(await h.requestThrough(port,address),expected,name);
  }
  if(cold) for(const {key,provider} of entries) assert.ok(!fs.existsSync(provider.path),'invalid data cached '+key);
  assert.equal(queries,0,'extra DNS queries during routing');
  console.log('Concord routing passed');
  await call('engine.stop');
}
run().catch(e=>{console.error('Error: Concord '+e.message.split('\n')[0],e.code==='ERR_ASSERTION' && typeof e.actual==='string' && /^[A-Za-z]+$/.test(e.actual) ? e.actual : '');process.exitCode=1;}).finally(()=>h.cleanup());
