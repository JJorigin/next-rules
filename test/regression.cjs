/* Real-core routing tests with public classification data and loopback mock outbounds. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');
const net = require('node:net');
const vm = require('node:vm');
const {createHash, randomBytes} = require('node:crypto');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const resources = path.join(root, '.cache/resources');
const manifest = require(path.join(resources, 'manifest.json'));
const testV3 = process.argv.includes('--mmwx');
const variant = process.argv[2] || '1.19.34';
const binary = manifest.cores[variant];
assert.ok(binary, 'unknown core variant');
const exe = path.join(resources, binary.file);
assert.equal(createHash('sha256').update(fs.readFileSync(exe)).digest('hex'), binary.sha256);
const home = fs.mkdtempSync(path.join(root, '.cache/run-' + variant + '-'));
const harness = require('./harness.cjs')({flavor: variant === 'flclash' ? 'flclash' : 'verge', home, exe});
const {host, bind, close, wait, closers, udpServer, sendDatagram, fakeOutbound, requestThrough} = harness;
const normalize = value => JSON.parse(JSON.stringify(value));
const group = require('../tools/policy.cjs').group;
const sourceCache = require('../tools/provider-data.cjs');
const ctx = vm.createContext({});
vm.runInContext(fs.readFileSync(path.join(root, 'next-rules.js'), 'utf8'), ctx);
const panelFile = path.join(home, 'panel.json');
const merger = process.env.NEXT_RULES_MERGER || path.join(root, '.cache/panel-merge.exe');
execFileSync(merger, [path.join(root, '.cache/fragment.json'), panelFile], {windowsHide: true});
const panel = JSON.parse(fs.readFileSync(panelFile, 'utf8'));
assert.deepEqual(panel.rules, normalize(ctx.remoteFragment()).rules);
const observations = [];
const labels = ['default', 'ai', 'google', 'youtube', 'media', 'apac', 'telegram', 'apple', 'microsoft', 'crypto', 'software', 'direct'];
const nodeName = label => 'Test ' + label;
// These public resolver addresses are simulated targets. They are never contacted.
const ips = {cn: '223.5.5.5', foreign: '9.9.9.9', cn6: '2400:3200::1', foreign6: '2606:4700:4700::1111'};
let checks = 0;
function check(actual, expected, description) {
  assert.deepEqual(actual, expected, description);
  checks++;
}

async function localDNS() {
  const socket = udpServer();
  const port = await bind(socket, 'bind');
  closers.push(() => close(socket));
  socket.on('message', (query, remote) => {
    let offset = 12, domain = '';
    while (query[offset]) {
      const length = query[offset++];
      domain += (domain ? '.' : '') + query.subarray(offset, offset + length).toString();
      offset += length;
    }
    offset++;
    const type = query.readUInt16BE(offset);
    const question = query.subarray(12, offset + 4);
    const header = Buffer.alloc(12);
    query.copy(header, 0, 0, 2); header.writeUInt16BE(0x8180, 2); header.writeUInt16BE(1, 4);
    let answer = Buffer.alloc(0);
    if (type === 1) {
      header.writeUInt16BE(1, 6);
      const address = domain.includes('domestic-probe') || domain.includes('sentry-domestic') || domain.includes('auditcn') || domain === 'gemini.google.com' ? ips.cn : ips.foreign;
      answer = Buffer.from([0xc0, 0x0c, 0, 1, 0, 1, 0, 0, 0, 30, 0, 4, ...address.split('.').map(Number)]);
    }
    socket.send(Buffer.concat([header, question, answer]), remote.port, remote.address);
  });
  return port;
}

function requestAt(port, domain) {
  return new Promise(resolve => {
    const socket = net.createConnection({host, port});
    let body = '';
    socket.setTimeout(4000);
    socket.on('connect', () => socket.write('GET /audit HTTP/1.1\r\nHost: ' + domain + '\r\nConnection: close\r\n\r\n'));
    socket.on('data', data => body += data);
    socket.on('error', () => resolve('blocked'));
    socket.on('timeout', () => { socket.destroy(); resolve('timeout'); });
    socket.on('close', () => resolve(body.split('\r\n\r\n').slice(1).join('\r\n\r\n') || 'blocked'));
  });
}

async function run() {
  for (const [file, entry] of Object.entries(manifest.files)) {
    const data = fs.readFileSync(path.join(resources, file));
    check(createHash('sha256').update(data).digest('hex'), entry.sha256, file + ' provenance');
    fs.writeFileSync(path.join(home, file), data);
  }
  const controller = variant === 'flclash' ? await harness.flController() : await harness.vergeController();
  const mocks = {};
  for (const label of labels) mocks[label] = await fakeOutbound(label);
  const nodes = labels.map(label => ({name: nodeName(label), type: 'socks5', server: host, port: mocks[label].port, udp: true}));
  nodes.push({name: 'TCP-only', type: 'http', server: host, port: 1});
  nodes.push({name: 'Manual direct alias', type: 'direct'});
  nodes.push({name: '剩余流量：0', type: 'socks5', server: host, port: 1});
  nodes.push({...nodes[0], name:'Official HK 01'});
  nodes.push({...nodes[0], name:'官方 HK 01'});
  const mixedPort = await harness.reserveMixed();
  const dnsPort = await localDNS();
  const health = http.createServer((_req, res) => {res.writeHead(_req.url === '/unavailable' ? 503 : 204);res.end();});
  const healthPort = await bind(health, 'listen');
  closers.push(() => close(health));
  const tcpInlets = {}, udpInlets = {}, tunnels = [];
  // Keep every inlet bound until the core takes over. Asking Windows for an
  // ephemeral port and immediately releasing it can reuse one within a batch.
  const held = new Set();
  async function inlet(socket, method) {
    const port = await bind(socket, method);
    held.add(socket);
    return port;
  }
  async function releaseInlets() {
    const pending = Array.from(held);
    held.clear();
    await Promise.all(pending.map(close));
  }
  closers.push(releaseInlets);
  function address(value, port) { return (net.isIP(value) === 6 ? '[' + value + ']' : value) + ':' + port; }
  for (const [key, value] of Object.entries(ips)) {
    const port = await inlet(net.createServer(), 'listen');
    tcpInlets[key] = port;
    tunnels.push({network: ['tcp'], address: host + ':' + port, target: address(value, 80)});
  }
  const voice = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/sources/ai/openai-voice.json'), 'utf8'));
  const voiceAddresses = [];
  function collect(value) {
    if (Array.isArray(value)) return value.forEach(collect);
    if (value && typeof value === 'object') for (const [key, child] of Object.entries(value)) {
      if (key === 'ipv4Prefix' || key === 'ipv6Prefix') voiceAddresses.push(child.split('/')[0]);
      else collect(child);
    }
  }
  collect(voice);
  const ipCases = {voiceFirst: voiceAddresses[0], voiceLast: voiceAddresses.at(-1), voiceMiddle: voiceAddresses[Math.floor(voiceAddresses.length / 2)], telegram: '149.154.160.1', google: '74.125.250.129'};
  const tcpOwner = key => key.startsWith('voice') ? 'default' : key;
  for (const [key, value] of Object.entries(ipCases)) {
    const port = await inlet(net.createServer(), 'listen');
    tcpInlets[key] = port;
    tunnels.push({network: ['tcp'], address: host + ':' + port, target: address(value, 80)});
  }
  const udpTargets = {
    'stun.chat.bilibili.com': ['default', 3478], 'stun.voip.blackberry.com': ['default', 3478],
    'stun.l.google.com': ['google', 19302],
    'www.youtube.com': ['youtube', 443], 'probe.googlevideo.com': ['youtube', 443],
    'tv.apple.com': ['media', 443], 'www.max.com': ['media', 443], 'www.hulu.jp': ['apac', 443],
    'chatgpt.com': ['ai', 443], 'audit-default.iana.org': ['default', 443],
    ...Object.fromEntries(Object.entries(ipCases).map(([key, value]) => [value, key.startsWith('voice') ? ['ai', 3478] : [key, 443]]))
  };
  for (const [target, [, targetPort]] of Object.entries(udpTargets)) {
    const port = await inlet(udpServer(), 'bind');
    udpInlets[target] = port;
    tunnels.push({network: ['udp'], address: host + ':' + port, target: address(target, targetPort)});
  }
  const unrelatedVoicePort = await inlet(udpServer(), 'bind');
  udpInlets['voice-other-port'] = unrelatedVoicePort;
  tunnels.push({network: ['udp'], address: host + ':' + unrelatedVoicePort, target: address(ipCases.voiceFirst, 9999)});
  const processExecutables = {};
  for (const name of ['Cursor', 'cursor', 'Steam', 'steam', 'Discord', 'discord', 'WhatsApp', 'whatsapp', 'EpicGamesLauncher', 'epicgameslauncher']) {
    const directory = path.join(home, 'process-' + Object.keys(processExecutables).length);
    fs.mkdirSync(directory);
    const file = path.join(directory, name + '.exe');
    const firstCopy = Object.values(processExecutables)[0];
    if (firstCopy) {
      try { fs.linkSync(firstCopy, file); } catch { fs.copyFileSync(firstCopy, file); }
    } else fs.copyFileSync(process.execPath, file);
    closers.push(() => fs.unlinkSync(file));
    processExecutables[name] = file;
  }

  function profile(source, empty = false) {
    const runtime = {
      proxies: empty ? nodes.filter(node => node.type === 'direct') : nodes,
      mode: 'rule', 'allow-lan': false, 'mixed-port': mixedPort, 'log-level': 'error',
      'find-process-mode': 'always', 'geo-auto-update': false, 'geodata-mode': true,
      ipv6: true, tun: {enable: false},
      dns: {enable: true, ipv6: false, 'use-hosts': false, 'use-system-hosts': false,
        nameserver: [host + ':' + dnsPort], 'default-nameserver': [host + ':' + dnsPort]},
      tunnels, sniffer: {enable: true, 'parse-pure-ip': true, 'force-dns-mapping': true,
        'override-destination': false, sniff: {HTTP: {ports: [80], 'override-destination': false}}}
    };
    const config = source === 'js' ? normalize(ctx.main(normalize(runtime))) : {...normalize(panel), ...runtime};
    if (source === 'mmwx') {
      const input = empty ? (empty === 'metadata' ? nodes.filter(n=>n.name==='剩余流量：0') : [])
        : [...nodes,{...nodes[0],name:'traffic: 12'}];
      const rendered = require('./mmwx.cjs')(input);
      Object.assign(config, rendered, {proxies: rendered.proxies || []});
      if (empty) delete config['mixed-port'];
    }
    check(config.dns, runtime.dns, source + ': original DNS is used by the core');
    if (source === 'panel') config['proxy-groups'].find(g => g.name === 'PROXY').proxies = [...runtime.proxies.map(p => p.name), 'DIRECT'];
    if (!empty) config.rules = config.rules.map(rule => rule.replace(/,DIRECT(?=,|$)/g, ',' + nodeName('direct')));
    const auto = config['proxy-groups'].find(g => g.name === group.auto);
    if (auto) auto.url = 'http://' + host + ':' + healthPort;
    for (const [name, provider] of Object.entries(config['rule-providers'])) {
      if (provider.type !== 'http') continue;
      provider.type = 'file';
      provider.path = path.join(home, name + '.' + provider.format);
      if (provider.format === 'mrs') fs.copyFileSync(path.join(resources, 'telegram.mrs'), provider.path);
      else {
        const entry = sourceCache.providers[name.replace('next-rules-', '')];
        assert.ok(entry, 'missing snapshot');
        fs.writeFileSync(provider.path, provider.format === 'text' ? entry.payload.join('\n') + '\n' : 'payload:\n' + entry.payload.map(row => '  - ' + JSON.stringify(row)).join('\n') + '\n');
      }
      delete provider.url; delete provider.interval; delete provider.proxy;
    }
    return config;
  }
  async function selectAll() {
    for (const key of labels.filter(key => !['youtube', 'apac', 'direct'].includes(key))) await controller.select(group[key], nodeName(key));
    await controller.select(group.mediaAsia, nodeName('apac'));
  }
  // Send each marker exactly once. Keep observing every mock, including
  // DIRECT, until the last packet has also had time to arrive under load.
  async function probeUDP(source, reject) {
    const probes = Object.entries(udpTargets).map(([target, [expected]]) => ({
      target, expected: reject ? [] : [expected],
      description: (reject ? 'unsupported UDP must reject ' : 'UDP ') + target
    }));
    if (!reject) probes.push({target: 'voice-other-port', expected: ['default'],
      description: 'an unrelated UDP port does not use the voice route'});
    for (const probe of probes) {
      const marker = randomBytes(16);
      probe.id = marker.toString('hex');
      await sendDatagram(udpInlets[probe.target], marker);
      await wait(180);
    }
    await wait(1000);
    for (const probe of probes) {
      const received = labels.filter(label => mocks[label].packets.has(probe.id));
      check(received, probe.expected, source + ': ' + probe.description);
    }
  }
  async function ruleStates() {
    if (controller.api) return (await controller.api('/providers/rules')).json().providers;
    return Object.fromEntries((await controller.providers()).map(item => [item.name ?? item.Name, {ruleCount: item.count ?? item.Count}]));
  }
  async function loadedFileRules(skip = []) {
    for (let attempt = 0; attempt < 100; attempt++) {
      const loaded = await ruleStates();
      // An HTTP fallback can be non-empty before the file has finished loading.
      const ready = Object.entries(sourceCache.providers).every(([id, item]) =>
        !item.payload.length || skip.includes(id) ||
        loaded['next-rules-' + id]?.ruleCount === item.payload.length);
      if (ready && loaded['next-rules-telegram-ip']?.ruleCount > 0) return loaded;
      await wait(50);
    }
    throw Error('file rule providers did not finish loading');
  }
  for (const source of (testV3 ? ['mmwx'] : ['panel', 'js'])) {
    const initial = profile(source);
    await releaseInlets();
    await controller.setup(initial);
    const loaded = await loadedFileRules();
    for (const [id, entry] of Object.entries(sourceCache.providers)) {
      if (entry.payload.length) check(loaded['next-rules-' + id].ruleCount, entry.payload.length, source + ': all source rows parsed ' + id);
    }
    const state = await controller.all();
    for(const [key,name]of Object.entries(group))if(key!=='ads'){
      for(const candidate of ['Official HK 01','官方 HK 01'])check(state[name].all.includes(candidate),true,source+': legitimate official-named node '+name);
    }
    for (const key of Object.keys(group).filter(key => !['ads', 'auto'].includes(key))) {
      const candidates = state[group[key]].all;
      check(candidates.includes(nodeName('media')), true, source + ': ordinary names visible in ' + key);
      check(candidates.includes('剩余流量：0'), false, source + ': metadata excluded in ' + key);
      check(candidates.includes('DIRECT'), key !== 'default', source + ': manual DIRECT ' + key);
      check(candidates.includes('Manual direct alias'), key !== 'default', source + ': manual alias ' + key);
    }
    check(state[group.auto].all.includes('Manual direct alias'), false, 'auto excludes direct aliases');
    await selectAll();
    check(await controller.get(group.youtube), group.google, 'YouTube follows Google by default');
    const tests = {...require('./media-cases.cjs'),
      'grokusercontent.com': 'ai', 'spacexsi.com': 'ai', 'www.ku6.com': 'direct',
      'aicoinstorge.com': 'crypto', 'www.aicoin.com': 'crypto',
      'hses2.akamaized.net':'apac','ewcdn42.nowe.com':'apac',
      'productionresultssa5.blob.core.windows.net':'microsoft',
      '123vod-adaptive.akamaized.net':'media',
      'chatgpt-async-webps-prod-abc-123.webpubsub.azure.com':'ai',
      'apiproxy-device-prod-nlb-example.amazonaws.com':'media',
      'a-mihayo.akamaized.net':'direct',  'solscan.io': 'crypto',
      'dydx.trade': 'crypto', 'www.tradingview.com': 'default', 'api.gateio.ws': 'crypto',
      'lh3.googleusercontent.com': 'google', 'js.stripe.com': 'default', 'lovart.ai': 'ai',
      'store.steampowered.com': 'software','discord.com':'software', 'cdn.discordapp.com':'software','www.epicgames.com':'software','wa.me':'software','www.artstation.com':'default',
      'discord.gift':'software','steamdeck.com':'software', 'www.whatsapp.com':'software', 'www.tiktok.com': 'default',
      'www.deepseek.com': 'direct', 'www.doubao.com': 'direct', 'www.kimi.com': 'direct',
      'www.trae.cn': 'direct', 'www.trae.ai': 'ai',
      'api.openai.com': 'ai', 'api.anthropic.com': 'ai', 'storage.googleapis.com': 'google',
      'www.kimi.ai':'direct', 'www.qwen.ai':'direct','www.msn.cn': 'direct', 'api.msn.com': 'microsoft', 'assets.msn.com': 'microsoft',
      'img-s-msn-com.akamaized.net': 'microsoft', 'challenges.cloudflare.com': 'default',
      'in.appcenter.ms': 'microsoft', 'www.microsoft.com.cn': 'direct', 'lf3-static.bytednsdoc.com': 'direct',
      'odc.officeapps.live.com': 'microsoft', 'login.microsoftonline.com': 'microsoft',
      'audit.awsapps.com': 'default', 'codewhisperer.us-east-1.amazonaws.com': 'ai',
      'browser-intake-us5-datadoghq.com': 'default', 'audit.byteoversea.com': 'default',
      'auth0.openai.com': 'ai',
      '104.131.0.1': 'default',
      'copilot.microsoft.com': 'ai', 'api.binance.com': 'crypto',
      'telegram.org': 'telegram', 'outlook.live.com': 'microsoft',
      'sentry-domestic.audit.iana.org': 'default', 'domestic-probe.audit.iana.org': 'default',
      'audit-unknown.iana.org': 'default',
      'ad.qq.com': 'blocked', 'sdk.e.qq.com': 'blocked', 'ad.mi.com': 'blocked', 'ad.xiaomi.com': 'blocked'};
    for(const prefix of sourceCache.providers['claude-inbound'].payload) {
      const ip = prefix.split('/')[0];
      tests[ip.includes(':') ? '[' + ip + ']' : ip] = 'ai';
    }
    const tcp = {};
    for (const [target, expected] of Object.entries(tests)) {
      tcp[target] = await requestThrough(mixedPort, target);
      if (target === 'in.appcenter.ms') {
        // MetaCubeX has moved this Microsoft endpoint between its CN and Microsoft lists.
        check(['direct','microsoft'].includes(tcp[target]), true, source + ': Microsoft telemetry boundary');
      } else check(tcp[target], expected, source + ': ' + target);
    }
    await controller.select(group.youtube, nodeName('youtube'));
    for (const [target, expected] of [
      ['www.youtube.com', 'youtube'], ['probe.googlevideo.com', 'youtube'], ['i.ytimg.com', 'youtube'],
      ['youtubei.googleapis.com', 'youtube'], ['yt3.googleusercontent.com', 'youtube'],
      ['accounts.google.com', 'google'], ['gemini.google.com', 'ai']
    ]) {
      check(await requestThrough(mixedPort, target), expected, source + ': independent ' + target);
    }
    for (const host of ['context7.com','deepwiki.com','arena.ai','openrouter.ai','grok.com','api.x.ai','www.trae.ai']) {
      check(await requestAt(tcpInlets.cn,host),'ai',source + ': AI before domestic IP ' + host);
    }
    for (const host of ['envato.com','themeforest.net','liveperson.net','abc-dsn.algolia.net','clientstream.launchdarkly.com','location.microsoft.com','cdn.growthbook.io','ocsp.identrust.com','cdn.usefathom.com']) {
      check((await requestThrough(mixedPort,host)) === 'ai',false,source + ': shared ' + host);
    }
    const known = {};
    for (const [target, expected] of [['www.youtube.com', 'youtube'], ['accounts.google.com', 'google'], ['chatgpt.com', 'ai'], ['tv.apple.com', 'media'], ['www.max.com', 'media'], ['www.viu.com', 'apac'], ['www.baidu.com', 'direct'], ['audit-unknown.iana.org', null]]) {
      for (const key of ['cn', 'foreign', 'cn6', 'foreign6']) {
        const actual = await requestAt(tcpInlets[key], target);
        const wanted = expected || (key.startsWith('cn') ? 'direct' : 'default');
        check(actual, wanted, source + ': sniffed ' + target + '/' + key);
        known[target + '/' + key] = actual;
      }
    }
    for (const key of Object.keys(ipCases)) check(await requestAt(tcpInlets[key], ips.foreign), tcpOwner(key), source + ': owned IP ' + key);
    const processResults = {};
    for (const [name, executable] of Object.entries(processExecutables)) {
      const processFallback = name.toLowerCase() === 'cursor' ? 'ai' : 'software';
      for (const [target, expected] of [['www.baidu.com', 'direct'], [ips.cn, 'direct'],
        ['domestic-probe.audit.iana.org', processFallback], ['sentry-domestic.audit.iana.org', processFallback],
        ['audit-unknown.iana.org', processFallback], ['www.youtube.com', 'youtube']]) {
        const result = await requestThrough(mixedPort, target, executable);
        check(result, expected, source + ': actual process ' + name + '/' + target);
        processResults[name + '/' + target] = result;
      }
    }
    await probeUDP(source, false);
    for (const name of [group.ai, group.google, group.youtube, group.media, group.mediaAsia, group.telegram, group.default]) await controller.select(name, 'TCP-only');
    await probeUDP(source, true);
    for (const mode of testV3 ? [true,'metadata'] : [true]) {
      await controller.setup(profile(source, mode));
      const empty = await controller.all();
      if (testV3) {
        for (const [key,name] of Object.entries(group)) {
          if (key === 'auto' || key === 'ads') continue;
          check(empty[name].now, key === 'youtube' ? group.google : 'REJECT', 'V3 empty ' + key);
        }
      } else {
        check(empty[group.auto].all, ['REJECT'], source + ': empty auto');
        check(empty[group.auto].now, 'REJECT', source + ': empty auto exit');
        check(empty[group.default].all, [group.auto], source + ': empty default');
      }
    }
    // A failed CN download with no cache must not give the AI group a domestic app.
    for (const lost of ['meta-cn','extra-cn']) {
      const cfg=profile(source);
      Object.assign(cfg['rule-providers']['next-rules-'+lost],{
        type:'http',url:'http://'+host+':'+healthPort+'/unavailable',proxy:group.default,
        path:path.join(home,'missing-'+source+'-'+lost+'.txt')
      });
      await controller.setup(cfg);
      const rules=await loadedFileRules([lost]);
      check(rules['next-rules-'+lost].ruleCount,0,source+': no cached '+lost);
      await selectAll();
      await controller.select(group.youtube, nodeName('youtube')); // independent exit for the outage test
      for (const d of ['www.baidu.com','www.qq.com','www.jd.com','www.taobao.com','www.deepseek.com',
                       'www.doubao.com','www.kimi.ai','www.moonshot.ai','www.qwen.ai','www.qwenlm.ai',
                       'www.minimax.io','www.iqiyi.com','www.microsoft.com.cn','www.ggpht.cn','www.msn.cn']) {
        check(await requestThrough(mixedPort,d),'direct',source+': domestic entry missing '+lost+' '+d);
      }
      for (const [d,expected] of [['www.youtube.com','youtube'],['accounts.google.com','google'],
            ['www.chatgpt.com','ai'],['www.qoder.com','ai'],['lovart.ai','ai'],['www.iq.com','apac']]) {
        check(await requestThrough(mixedPort,d),expected,source+': foreign entry missing '+lost+' '+d);
      }
    }
    // An independent MetaCubeX view can corroborate AI while the primary is unavailable.
    const partial = profile(source);
    const missingView = partial['rule-providers']['next-rules-ai-domain'];
    missingView.type = 'http';missingView.url = 'http://' + host + ':' + healthPort + '/unavailable';
    missingView.proxy = group.default;missingView.path = path.join(home, 'partial-' + source + '-ai-domain.yaml');
    await controller.setup(partial);
    const partialState = await loadedFileRules(['ai-domain']);
    check(partialState['next-rules-ai-domain'].ruleCount, 0, source + ': startup AI rules');
    await selectAll();
    for (const target of ['auditcn.chatgpt.com', 'gemini.google.com', 'copilot.microsoft.com', 'www.baidu.com', 'www.deepseek.com', 'www.kimi.com', 'auditcn.kimi.ai', 'auditcn.moonshot.ai']) {
      check(await requestThrough(mixedPort, target), ['www.baidu.com','www.deepseek.com','www.kimi.com','auditcn.kimi.ai','auditcn.moonshot.ai'].includes(target) ? 'direct' : 'ai', source + ': verified match with missing precise view ' + target);
    }
    for (const target of ["firefly.adobe.com","www.qoder.com","lovart.ai","anthropic.com.cn"]){
      for(const exit of [await requestThrough(mixedPort,target), await requestAt(tcpInlets.cn,target)])
        check(["ai","blocked"].includes(exit),true,source+": missed primary cannot send protected AI to a different exit "+target);
    }
    const misses = {};
    if (["verge260","1.19.36"].includes(variant)) {
      const probes = [...new Set(sourceCache.providers["ai-domain"].payload.flatMap(r=>{
        const [kind,host]=r.split(",");
        return kind==="DOMAIN" ? [host] : [host,"nrtest."+host];
      }))];
      for(let i=0;i<probes.length;i+=6) await Promise.all(probes.slice(i,i+6).map(async host=>{
        const exits = [await requestThrough(mixedPort,host),await requestAt(tcpInlets.cn,host)];
        for (const value of exits)
          check(["ai","blocked"].includes(value),true,source+": AI loss must not reach another exit");
        const pair=exits.join("/");
        misses[pair]=(misses[pair]||0)+1;
      }));
    }
    // On either lost safety file, a failure of the primary must not route protected
    // services through DIRECT. A surviving safety file still permits ordinary traffic.
    if (source === 'panel' && ["verge260","1.19.36"].includes(variant)) {
      for (const missing of [["ai-domain","ai-stop"], ["ai-domain","ai-check"],
                             ["ai-stop","ai-check"]]) {
        const cfg=profile(source);
        for(const id of missing) Object.assign(cfg['rule-providers']['next-rules-'+id], {
          type:'http',url:'http://'+host+':'+healthPort+'/unavailable',proxy:group.default,
          path:path.join(home,'missing-'+id+'.yaml')
        });
        await controller.setup(cfg);
        const state=await loadedFileRules(missing);
        for (const id of missing) check(state['next-rules-'+id].ruleCount,0,'absent '+id);
        await selectAll();
        const hasMain=missing.includes('ai-domain')===false;
        for (const h of ['www.qoder.com','firefly.adobe.com','lovart.ai','anthropic.com.cn','copilot.microsoft.com']) {
          for(const exit of [await requestThrough(mixedPort,h),await requestAt(tcpInlets.cn,h)])
            check((hasMain?['ai']:['ai','blocked']).includes(exit),true,'AI double loss must not leak');
        }
        for(const h of ['www.baidu.com','www.kimi.com','www.deepseek.com'])
          check(await requestThrough(mixedPort,h),'direct','domestic routes must survive protection list outages');
      }
    }
    if (source === 'panel' && ['verge260','1.19.36'].includes(variant)) {
      const six=['ai-domain','ai-check','ai-stop','meta-apac-priority','crypto-priority','priority-guard'];
      for (const missing of [six,[...six,'meta-cn','extra-ai-native','meta-ai-native','meta-ai']]) {
        const cfg=profile(source);
        for (const id of missing) Object.assign(cfg['rule-providers']['next-rules-'+id],{
          type:'http',url:'http://'+host+':'+healthPort+'/unavailable',proxy:group.default,
          path:path.join(home,'failed-'+missing.length+'-'+id+'.yaml')
        });
        await controller.setup(cfg);
        const state=await loadedFileRules(missing);
        for(const id of missing)check(state['next-rules-'+id].ruleCount,0,'absent '+id);
        await selectAll();
        const routes=new Map();
        for(const row of sourceCache.providers['ai-domain'].payload){
          const [kind,target]=row.split(',');
          routes.set(target,'ai');
          if(kind==='DOMAIN-SUFFIX')routes.set('nrtest.'+target,'ai');
        }
        for(const id of ['iq.com','dreamcast.hk','biliintl.com'])routes.set(id,'apac');
        routes.set('aicoinstorge.com','crypto');
        for(const id of ['www.baidu.com','www.iqiyi.com','www.bilibili.com','www.kimi.com','rh-images.xiaoyaoyou.com','xiaoyaoyou.com','x.rh-hk-images.xiaoyaoyou.com'])routes.set(id,'direct');
        const rows=[...routes];
        for(let i=0;i<rows.length;i+=6)await Promise.all(rows.slice(i,i+6).map(async ([id,want])=>{
          check(await requestThrough(mixedPort,id),want,missing.length+' lost, domain '+id);
          check(await requestAt(tcpInlets.cn,id),want,missing.length+' lost, known CN address '+id);
        }));
      }
    }
    // A stale response must not override a newer positive match. Repeat each
    // request with only a hostname and with the same hostname over a CN address.
    if (source === 'panel' && ['verge260','1.19.36'].includes(variant)) {
      const primary='ai-domain', stop='ai-stop', checkList='ai-check';
      const hostName='new-single-feed.audit.iana.org';
      const permutations=[
        [[primary,stop,checkList], [], 'ai'],
        [[primary], [], 'ai'],
        [[stop], [], 'blocked'],
        [[checkList], [], 'blocked'],
        [[stop], [primary], 'blocked'],
        [[checkList], [primary,stop], 'blocked'],
        [[primary], [stop,checkList], 'ai'],
        [[stop,checkList], [primary], 'blocked'],
        [['meta-ai'], [], 'ai']
      ];
      for (const [updates,losses,expected] of permutations) {
        const cfg=profile(source);
        for (const id of updates) {
          const p=cfg['rule-providers']['next-rules-'+id];
          fs.appendFileSync(p.path,p.format==='text'?'+.'+hostName+'\n':'  - "DOMAIN-SUFFIX,'+hostName+'"\n');
        }
        for (const id of losses) {
          Object.assign(cfg['rule-providers']['next-rules-'+id], {
            type:'http', url:'http://'+host+':'+healthPort+'/unavailable',proxy:group.default,
            path:path.join(home,'mixed-absent-'+id+'.yaml')
          });
        }
        await controller.setup(cfg);
        const status=await loadedFileRules(losses.concat(updates));
        for(const id of losses) check(status['next-rules-'+id].ruleCount,0,'missing '+id);
        for(const id of updates)
          check(status['next-rules-'+id].ruleCount,sourceCache.providers[id].payload.length+1,'updated '+id);
        await selectAll();
        await controller.select(group.youtube,nodeName('youtube'));
        for (const [target,route] of [[hostName,expected],['www.baidu.com','direct'],['www.kimi.ai','direct'],
                                       ['www.qwen.ai','direct'],['accounts.google.com','google'],['www.youtube.com','youtube'],['google.ai','ai']]) {
          const actual=[await requestThrough(mixedPort,target),await requestAt(tcpInlets.cn,target)];
          check(actual,[route,route],'mixed independent snapshots '+updates.join('/')+' '+target);
        }
        check(await requestAt(tcpInlets.cn,'unlisted-domestic.audit.iana.org'),'direct','unknown at known domestic IP');
      }
    }
    // No valid cache or first download is available.
    const cold = profile(source);
    // When every remote file is absent even the local classification is unavailable.
    // Only the harness readiness socket has a dedicated probe rule. No test target uses this port.
    assert.ok(healthPort>1024 && ![3478,19302,9999].includes(healthPort));
    cold.rules.unshift('AND,((IP-CIDR,'+host+'/32,no-resolve),(DST-PORT,'+healthPort+')),DIRECT');
    for (const [name, provider] of Object.entries(cold['rule-providers'])) {
      if (provider.type !== 'file') continue;
      provider.type = 'http'; provider.url = 'http://' + host + ':' + healthPort + '/unavailable';
      provider.proxy = group.default; provider.interval = 86400;
      provider.path = path.join(home, 'cold-' + source + '-' + name + '.' + provider.format);
    }
    await controller.setup(cold);
    await selectAll();
    const unavailable = await ruleStates();
    for (const id of Object.keys(sourceCache.providers).filter(id => sourceCache.providers[id].payload.length)) {
      check(unavailable['next-rules-' + id].ruleCount, cold['rule-providers']['next-rules-' + id].payload?.length || 0, source + ': verified first-download fallback ' + id);
    }
    // Without any data, the only possible outcome is rejection, including for unknown targets.
    const degraded={};
    for (const target of ["chatgpt.com","gemini.google.com","copilot.microsoft.com","api.binance.com",
      "www.linetv.tw","www.baidu.com","www.qwen.ai","www.kimi.ai","www.trae.cn","aicoinstorge.com",
      "www.viu.com","www.youtube.com","www.channel4.com","www.crunchyroll.com","audit-unknown.iana.org",
      "grokusercontent.com","spacexsi.com","lovart.ai","nrtest.lovart.ai","grok.com","www.qoder.com","api.x.ai",
      "openrouter.ai","www.trae.ai","trae-api-sg.mchost.guru","anthropic.com.cn"]) {
      const hits = [await requestThrough(mixedPort,target), await requestAt(tcpInlets.cn,target)];
      check(hits,["blocked","blocked"],source+": no rules must never fall through "+target);
      degraded[target] = hits;
    }
    for(const target of ["cn","telegram","google"])
      check(await requestAt(tcpInlets[target],ips.foreign),"blocked",source+": offline known address");
    for(const prefix of require("../data/state/cn-conflicts.json")){
      const addr = prefix.split("/")[0];
      check(await requestThrough(mixedPort,addr.includes(":")?"["+addr+"]":addr),"blocked",source+": offline CN overlap");
    }
    // Offline installation gate. Rehydrate every cached file from the verified release
    // without changing the provider type, disabling user DNS, or using a real subscription.
    if (['1.19.35','1.19.36','verge260'].includes(variant) && source === 'panel') {
      const manifest=require('../rules/manifest.json').files;
      for (const [key,p] of Object.entries(cold['rule-providers'])) {
        if (p.type!=='http') continue;
        const meta=manifest[key.slice('next-rules-'.length)];
        const data=fs.readFileSync(meta.path);
        check(require('node:crypto').createHash('sha256').update(data).digest('hex'),meta.sha256,'verified cached file');
        fs.writeFileSync(p.path,data);
      }
      await controller.setup(cold);
      await loadedFileRules([]);
      await selectAll();
      for (const [host,wanted] of Object.entries({'www.linetv.tw':'apac','www.channel4.com':'media','www.crunchyroll.com':'media','www.bitmart.com':'crypto'})) {
        check(await requestThrough(mixedPort,host),wanted,source + ': prefilled ' + host);
        check(await requestAt(tcpInlets.cn,host),wanted,source + ': prefilled with known address ' + host);
      }
      const rows = sourceCache.providers['ai-domain'].payload;
      const targets = rows.flatMap(row => {
        const [kind,host] = row.split(',');
        return kind==='DOMAIN' ? [host] : [host,'nrtest.' + host];
      });
      for (let i=0;i<targets.length;i+=4) {
        await Promise.all(targets.slice(i,i+4).map(async host=>{
          check(await requestThrough(mixedPort,host),'ai','offline verified cache domain '+host);
          check(await requestAt(tcpInlets.cn,host),'ai','offline verified cache with known address '+host);
        }));
      }
    }
    observations.push({source, tcp, known, processResults, primaryLoss: misses, failedColdStart: {providersOffline: Object.keys(sourceCache.providers), classificationReady: false, observedRoutes: degraded}});
  }
  if (testV3) return controller.version();
  const supplied = profile('js');
  const providerFile = path.join(home, 'node-provider.json');
  fs.writeFileSync(providerFile, JSON.stringify({proxies: supplied.proxies}));
  const providerInput = {...supplied, proxies: [nodes.find(node => node.name === nodeName('direct'))], 'proxy-groups': [], rules: [], 'rule-providers': {},
    'proxy-providers': {subscription: {type: 'file', path: providerFile}}};
  const withProvider = normalize(ctx.main(providerInput));
  check(withProvider.dns, supplied.dns, 'local DNS is preserved with file node providers');
  withProvider.rules = withProvider.rules.map(row => row.replace(/,DIRECT(?=,|$)/g, ',' + nodeName('direct')));
  for (const [name, provider] of Object.entries(withProvider['rule-providers'])) {
    withProvider['rule-providers'][name] = supplied['rule-providers'][name];
  }
  withProvider['proxy-groups'].find(g => g.name === group.auto).url = 'http://' + host + ':' + healthPort;
  withProvider['log-level'] = 'debug';
  await controller.setup(withProvider);
  await loadedFileRules();
  const providerState = await controller.all();
  check(providerState[group.ai].all.includes(nodeName('ai')), true, 'file node provider visible');
  check(providerState[group.auto].all.includes('Manual direct alias'), false, 'provider direct alias excluded from auto');
  check(providerState[group.ai].all.includes('DIRECT'), true, 'provider scene retains manual DIRECT');
  await controller.select(group.ai, nodeName('ai'));
  await controller.select(group.default, nodeName('default'));
  // An HTTP CONNECT acknowledgement alone can precede a usable proxy provider.
  // Require a complete request to a different mock destination before measuring AI.
  let ready = false;
  for (let attempt = 0; attempt < 40; attempt++) {
    if (await requestThrough(mixedPort, 'readiness.audit.iana.org') === 'default') { ready = true; break; }
    await wait(100);
  }
  check(ready, true, 'provider handles full HTTP response');
  check(await requestThrough(mixedPort, 'chatgpt.com'), 'ai', 'file node provider usable');
  return controller.version();
}
let version;
run().then(value => {version = value;}).catch(error => {
  process.exitCode = 1;
  console.error(error.stack);
  console.error(harness.logs().split(/\r?\n/).slice(-20).join('\n'));
}).finally(async () => {
  await harness.cleanup();
  const result = {variant, version, checks, failed: Boolean(process.exitCode), observations,
    scope: 'Loopback rule selection and UDP rejection, actual process names, controlled DNS and known-IP sniffing. No system TUN, public exit, login, playback or comprehensive WebRTC guarantee.'};
  fs.writeFileSync(path.join(root, '.cache/results-' + (testV3 ? 'mmwx-' : '') + variant + '.json'), JSON.stringify(result, null, 2) + '\n');
  fs.writeFileSync(path.join(home, 'core.log'), harness.logs());
  console.log(JSON.stringify({variant, version, checks, failed: result.failed}));
});
