// Exercise actual DNS policies with two loopback resolvers and synthetic records.
// Neither the OS resolver nor an existing subscription is used.
const assert = require('node:assert/strict');
const {Resolver} = require('node:dns').promises;
const {createHash} = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const variant = process.argv[2];
const resources = path.resolve('.cache/resources');
const manifest = require(path.join(resources, 'manifest.json'));
const home = fs.mkdtempSync(path.resolve('.cache/dns-upgrade-'));
const exe = path.join(resources, manifest.cores[variant].file);
assert.equal(createHash('sha256').update(fs.readFileSync(exe)).digest('hex'), manifest.cores[variant].sha256);
const h = require('./harness.cjs')({flavor:'verge', home, exe});

function load(filename) {
  const context = vm.createContext({});
  vm.runInContext(fs.readFileSync(filename, 'utf8'), context);
  return input => JSON.parse(JSON.stringify(context.main(structuredClone(input))));
}

async function resolver(address) {
  const socket = h.udpServer();
  const port = await h.bind(socket, 'bind');
  h.closers.push(() => h.close(socket));
  socket.on('message', (query, remote) => {
    let end = 12;
    while (query[end]) end += query[end] + 1;
    end++;
    const isA = query.readUInt16BE(end) === 1;
    const header = Buffer.alloc(12);
    query.copy(header, 0, 0, 2);
    header.writeUInt16BE(0x8180, 2);
    header.writeUInt16BE(1, 4);
    header.writeUInt16BE(Number(isA), 6);
    const answer = isA ? Buffer.from([0xc0,12,0,1,0,1,0,0,0,30,0,4,...address.split('.').map(Number)]) : Buffer.alloc(0);
    socket.send(Buffer.concat([header,query.subarray(12,end+4),answer]),remote.port,remote.address);
  });
  return h.host+':'+port;
}

async function run() {
  const fallbackIP='192.0.2.30', selectedIP='192.0.2.31';
  const fallback=await resolver(fallbackIP), selected=await resolver(selectedIP);
  for (const file of Object.keys(manifest.files)) fs.copyFileSync(path.join(resources,file),path.join(home,file));
  const controller=await h.vergeController();
  const apply=load('next-rules.js'), key='next-rules-ai-domain';
  let checks=0;
  for (const previous of [true,false]) {
    const create=apply;
    const original=create({proxies:[{name:'test',type:'socks5',server:h.host,port:1,udp:true}]});
    const sources=original['rule-providers'];
    if(previous) sources[key] = {...Object.values(require('./fixtures/subscriptions.json').legacyProvider)[0]};
    sources[key].payload=['DOMAIN,selected.audit.iana.org'];
    for (const label of ['first','last']) {
      sources[label]={type:'inline',behavior:'domain',payload:[label+'.audit.iana.org']};
    }
    const listen=h.host+':'+await h.reserve(h.udpServer,'bind');
    original.dns={enable:true,listen,'enhanced-mode':'redir-host','use-hosts':false,'use-system-hosts':false,
      nameserver:[fallback],'default-nameserver':[fallback],
      'nameserver-policy':{['rule-set:first,'+key+',last']:[selected]}};
    const next=apply(original);
    const providers=next['rule-providers'];
    assert.deepEqual(next.dns,original.dns);
    assert.deepEqual(providers[key],sources[key]);
    assert.ok(providers[key+'-2']);
    assert.deepEqual(apply(next),next);
    // Use the verified local distribution and the preserved user's synthetic DNS data.
    for (const [id,item] of Object.entries(providers)) {
      if (item.type!=='http') continue;
      if (id===key) {
        providers[id]={type:'inline',behavior:'classical',payload:item.payload};
        continue;
      }
      const source=item.url.split('@main/')[1];
      assert.ok(source.startsWith('rules/sets/') && !source.includes('..'));
      const file=path.join(home,id+'.'+item.format);
      fs.copyFileSync(source,file);
      providers[id]={type:'file',behavior:item.behavior,format:item.format,path:file};
    }
    for (const group of next['proxy-groups']) if (group.url) group.url='http://'+h.host+':1/ok';
    await controller.setup({...next,mode:'rule',tun:{enable:false},'geo-auto-update':false});
    const client=new Resolver({timeout:1500,tries:2});
    client.setServers([listen]);
    for (const label of ['first','selected','last','control']) {
      const answers=await client.resolve4(label+'.audit.iana.org');
      assert.deepEqual(answers,[label==='control'?fallbackIP:selectedIP],label);
      checks++;
    }
  }
  console.log(JSON.stringify({variant,checks}));
}
run().catch(error => {console.error(error.stack);process.exitCode=1;}).finally(()=>h.cleanup());
