
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const policy = require("./policy.cjs");

const script = fs.readFileSync(path.join(__dirname, "../next-rules.js"), "utf8");
const ctx = vm.createContext({});
vm.runInContext(script, ctx);
const normalize = (value) => JSON.parse(JSON.stringify(value));
const remote = normalize(ctx.remoteFragment());
const groups = (config) => Object.fromEntries(config["proxy-groups"].map((g) => [g.name, g]));
const group = policy.group;
const proxies = [
  { name: "[海外] Verified", type: "socks5", server: "127.0.0.1", port: 1 },
  { name: "Unverified", type: "socks5", server: "127.0.0.1", port: 1 },
  { name: "[海外] Direct alias", type: "direct" }
];
const base = {
  proxies,
  dns: {
    enable: true,
    "enhanced-mode": "redir-host",
    ipv6: false,
    nameserver: ["https://dns.example.test/dns-query"],
    fallback: ["https://backup.example.test/dns-query"],
    "nameserver-policy": { "+.corp.example.test": ["system"] },
    "proxy-server-nameserver": ["https://nodes.example.test/dns-query"],
    "direct-nameserver": ["system"]
  },
  tun: { enable: false, "strict-route": true },
  ipv6: true, hosts: { "example.test": "127.0.0.1" }, mode: "rule"
};
const local = normalize(ctx.main(normalize(base)));
assert.deepEqual(remote.rules, local.rules);
assert.deepEqual(remote["rule-providers"], local["rule-providers"]);
assert.deepEqual(Object.keys(remote).sort(), ["proxy-groups", "rule-providers", "rules"]);
for (const key of Object.keys(base)) assert.deepEqual(local[key], base[key], key + " must survive");
assert.ok(!Object.hasOwn(normalize(ctx.main({})), "dns"), "the local script leaves absent DNS absent");

for (const config of [remote, local]) {
  const guard = config === remote ? ["REJECT"] : [];
  const map = groups(config);
  for (const [key, name] of Object.entries(group)) {
    const entry = map[name];
    if (key === "ads") continue;
    assert.equal(entry["empty-fallback"], "REJECT", name);
    if (key === "auto" || key === "default") {
      assert.ok(!entry.proxies?.includes("DIRECT"), name);
      assert.ok(entry["exclude-type"].split("|").includes("Direct"), name);
    } else if (key === "youtube") {
      assert.deepEqual(entry.proxies.slice(0, 3 + guard.length), [group.google, group.auto, ...guard, "DIRECT"], name);
      assert.equal(entry["default-selected"], group.google, name);
    } else {
      assert.deepEqual(entry.proxies.slice(0, 2 + guard.length), [group.auto, ...guard, "DIRECT"], name);
      assert.equal(entry["default-selected"], group.auto, name);
    }
  }
}
assert.deepEqual(groups(local)[group.ai].proxies.slice(2), proxies.map((node) => node.name), "ordinary node names and manual direct aliases survive");
assert.ok(!groups(remote)[group.ai].filter, "remote subscriptions do not require a name marker");
assert.deepEqual(groups(normalize(ctx.main({})))[group.auto].proxies, ["REJECT"]);
assert.deepEqual(normalize(ctx.main(normalize(local))), local, "script idempotence");

const retained = {
  type: "file", behavior: "ipcidr", format: "text",
  path: "C:/mock/providers/next-rules/TELEGRAM-IP.TXT"
};
const conflict = normalize(ctx.main({
  proxies: [...proxies, { ...proxies[0], name: group.ai }],
  "rule-providers": { legacy: retained, "next-rules-ai-context": { type: "inline", behavior: "domain", payload: ["fixture.invalid"] } },
  "sub-rules": { legacy: ["RULE-SET,legacy,DIRECT"] }
}));
assert.deepEqual(conflict["rule-providers"].legacy, retained);
assert.equal(conflict["rule-providers"]["next-rules-telegram-ip-2"].path, "./providers/next-rules/telegram-ip-2.txt");
assert.ok(conflict.rules.includes("RULE-SET,next-rules-ai-context-2," + group.ai + " · Next-Rules,no-resolve"));
assert.ok(conflict.rules.includes("AND,((NETWORK,UDP),(RULE-SET,next-rules-ai-context-2,no-resolve)),REJECT"));
assert.ok(conflict.rules.includes("AND,((NETWORK,UDP),(RULE-SET,next-rules-telegram-ip-2,no-resolve)),REJECT"));
assert.deepEqual(conflict["sub-rules"], { legacy: ["RULE-SET,legacy,DIRECT"] });

const rules = remote.rules;
const named = (id,target) => "RULE-SET,next-rules-" + id + "," + target + ",no-resolve";
const ruleIndex = (id,target) => {
  const i = rules.indexOf(named(id,target));
  assert.ok(i>=0, id+" belongs to "+target);
  if (Object.values(group).includes(target) && target!==group.ads)
    assert.equal(rules[i+1], "AND,((NETWORK,UDP),(RULE-SET,next-rules-"+id+",no-resolve)),REJECT");
  return i;
};
const direct = ruleIndex("meta-cn","DIRECT");
const privateIp = ruleIndex("local-ip","DIRECT");
const domesticIp = ruleIndex("meta-cn-ip","DIRECT");
const aiIndex = ruleIndex("ai-context",group.ai);
const domainIndex = ruleIndex("ai-domain",group.ai);
const early = ruleIndex("meta-apac-priority",group.mediaAsia);
const guard=ruleIndex("ai-stop","REJECT");
for (const key of ["ai-stop","ai-check"]) {
  const stop=ruleIndex(key,"REJECT");
  const confirm="(RULE-SET,next-rules-meta-ai,no-resolve),(RULE-SET,next-rules-"+key+",no-resolve)";
  const pos=rules.indexOf("AND,("+confirm+"),"+group.ai);
  assert.ok(pos>domainIndex && pos<stop && stop<direct);
  assert.equal(rules[pos+1],"AND,((NETWORK,UDP),"+confirm+"),REJECT");
}
for (const rule of rules) {
  assert.ok(!/(?:^|\()(?:GEOIP|GEOSITE|DOMAIN[-A-Z]*|IP-[A-Z0-9-]+|PROCESS-[A-Z-]+|DST-PORT),/.test(rule),rule);
  for (const [matcher] of rule.matchAll(/(?:^|\()RULE-SET,[^()]+/g))
    assert.ok(matcher.endsWith(",no-resolve"),"rule must not request DNS: "+rule);
}
assert.ok(privateIp < domainIndex && domainIndex < guard && guard < early && early < direct && direct < domesticIp && domesticIp < aiIndex);
assert.ok(ruleIndex("meta-ads",group.ads)<direct);
assert.ok(domesticIp < ruleIndex("software",group.software));
assert.ok(ruleIndex("meta-cn-priority","DIRECT") < ruleIndex("crypto-priority",group.crypto));
assert.ok(ruleIndex("crypto-priority",group.crypto)<direct);
const youtubeIndex=ruleIndex("meta-youtube",group.youtube);
const googleIndex=ruleIndex("meta-google",group.google);
const disneyIndex=ruleIndex("meta-media-global",group.media);
const apacIndex=ruleIndex("meta-media-apac",group.mediaAsia);
assert.ok(direct < youtubeIndex && youtubeIndex < googleIndex && googleIndex < apacIndex);
assert.ok(apacIndex < disneyIndex && disneyIndex < ruleIndex("meta-apple",group.apple));
const inputs=require("../data/meta/manifest.json").groups;
for(const tag of ["hbo","primevideo","spotify","twitch","apple-tvplus"])
  assert.ok(inputs["media-global"].inputs["geo/geosite/"+tag+".list"]);
const media = require("../config/media-platforms.json");
const mediaCategories = [...media.global, ...media.apac].filter((item) => item.geosite).map((item) => item.geosite);
const mediaProviderIds = [...media.global, ...media.apac].filter((item) => item.id).map((item) => item.id);
assert.equal(new Set(mediaCategories).size, mediaCategories.length, "each service category has one media owner");
assert.equal(new Set(mediaProviderIds).size, mediaProviderIds.length, "supplementary provider ids are unique");
for (const [section, owner] of [["global", group.media], ["apac", group.mediaAsia]]) {
  for (const item of media[section]) {
    if (item.geosite) {
      const input="geo/geosite/"+item.geosite+".list";
      assert.ok(inputs["media-"+section].inputs[input],item.name);
      assert.equal(!!inputs["apac-priority"].inputs[input],!!item.beforeCN,item.name);
    }
    else {
      const provider = remote["rule-providers"]["next-rules-media-" + item.id];
      assert.equal(provider.type, "http", item.name);
      const extension = item.format === "text" ? "txt" : "yaml";
      const file = item.id + ".yaml";
      assert.equal(provider.url, "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/" + file, item.name);
      assert.equal(provider.interval, 86400, item.name);
      assert.ok(rules.some((rule) =>
        rule.includes("RULE-SET,next-rules-media-" + item.id) &&
        (rule.endsWith("," + owner) || rule.endsWith("," + owner + ",no-resolve"))), item.name);
    }
  }
}
assert.ok(ruleIndex("media-hulujp",group.mediaAsia)<disneyIndex);
assert.ok(!mediaCategories.some(tag=>/^(?:bilibili|iqiyi|tiktok|category-entertainment|naver|coupang|dmm)$/i.test(tag)));
for (const id of ["apple","telegram","microsoft"]) assert.ok(ruleIndex("meta-"+id,group[id])<domesticIp);
const legacyName = "🔍 谷歌服务(含油管) [自选]";
const migrated = normalize(ctx.main({
  proxies,
  "proxy-groups": [
    { name: legacyName, type: "select", proxies: ["DIRECT"] },
    { name: legacyName + " · Next-Rules 2", type: "select", proxies: ["DIRECT"] }
  ]
}));
assert.ok(!migrated["proxy-groups"].some((entry) => entry.name.startsWith(legacyName)), "unused combined selectors are removed");
const oldMedia = normalize(ctx.main({proxies, "proxy-groups": [{name: "🎬 流媒体 [自选]", type: "select", proxies: ["DIRECT"]}]}));
assert.ok(!groups(oldMedia)["🎬 流媒体 [自选]"], "the obsolete single media selector is removed");
const dependent = normalize(ctx.main({
  proxies,
  dns: { nameserver: ["https://example.test/dns-query#" + encodeURIComponent(legacyName)] },
  "proxy-groups": [{ name: legacyName, type: "select", proxies: ["DIRECT"] }]
}));
assert.deepEqual(groups(dependent)[legacyName].proxies, ["DIRECT"], "the original DNS exit selector is kept");
const renamed = normalize(ctx.main({
  proxies: [...proxies, { ...proxies[0], name: group.google }, { ...proxies[0], name: group.youtube }]
}));
const renamedYoutube = groups(renamed)[group.youtube + " · Next-Rules"];
assert.equal(renamedYoutube["default-selected"], group.google + " · Next-Rules");
assert.equal(renamedYoutube.proxies[0], group.google + " · Next-Rules", "the follow reference uses the allocated group name");
const supplementaryConflict = normalize(ctx.main({
  proxies,
  "rule-providers": {"next-rules-media-linetv": {type: "inline", behavior: "classical", payload: ["DOMAIN,legacy.example"]}}
}));
assert.ok(supplementaryConflict.rules.includes(
  "RULE-SET,next-rules-media-linetv-2," + group.mediaAsia + ",no-resolve"
), "renamed media provider must stay linked");
assert.deepEqual(rules.slice(-3), [named("default-traffic",group.default), "AND,((NETWORK,UDP),(RULE-SET,next-rules-default-traffic,no-resolve)),REJECT","MATCH,REJECT"]);

const sourceCache = require("./provider-data.cjs");
const aiProvider = remote["rule-providers"]["next-rules-ai-context"];
const ai = sourceCache.upstream_ai.payload;
assert.equal(aiProvider.type, "http");
assert.equal(aiProvider.url, "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/context.yaml");
assert.equal(sourceCache.upstream_ai.url, "https://raw.githubusercontent.com/VPSDance/ai-proxy-rules/main/rules/clash/global.yaml");
assert.ok(!Object.hasOwn(aiProvider, "payload"), "the AI list is fetched remotely instead of embedded in the template");
for (const host of ["openai.com", "chatgpt.com", "claude.ai", "gemini.google.com", "cursor.com", "copilot.microsoft.com"]) {
  const suffix = "DOMAIN-SUFFIX," + host;
  const covered = sourceCache.providers["ai-domain"].payload.includes(suffix) ||
    ["meta-ai-native","meta-ai"].some(key => sourceCache.providers[key].payload.includes("+."+host));
  assert.ok(covered && sourceCache.providers["ai-stop"].payload.includes(suffix), "missing effective AI route: "+host);
}
const excluded = new Set(sourceCache.upstream_ai.excluded);
const activeAi = ai.filter(row => !excluded.has(row));
const apexSource = require("../data/sources/index.json").sources.ai.narrowed || [];
const privateSuffix = new Set(require("../data/meta/suffixes.json").private);
const narrowed = apexSource.map(row => {
  const [kind,host]=row.split(",");
  assert.ok(kind==="DOMAIN-SUFFIX" && privateSuffix.has(host) && excluded.has(row) && ai.includes(row));
  return "DOMAIN,"+host;
});
assert.deepEqual(sourceCache.providers["ai-domain"].payload, [...new Set([...activeAi.filter((row) => /^(DOMAIN|DOMAIN-SUFFIX),/.test(row)),...narrowed])]);
const activeRegex = activeAi.filter((row) => row.startsWith("DOMAIN-REGEX,"));
assert.deepEqual(sourceCache.providers["ai-regex"].payload, [
  ...(activeRegex.length ? activeRegex : ["DOMAIN-REGEX,a^"]), ...sourceCache.providers["ai-stop"].payload
]);
assert.ok(ruleIndex("ai-regex",group.ai)<direct);
assert.deepEqual(sourceCache.providers["ai-context"].payload, activeAi.filter(row => !/^(DOMAIN|DOMAIN-SUFFIX|DOMAIN-REGEX),/.test(row)));
for (const row of ["DOMAIN,assets.msn.com", "DOMAIN,api.msn.com", "DOMAIN,api.cloudflare.com", "IP-ASN,14061,no-resolve"]) {
  assert.ok(excluded.has(row) || !ai.includes(row), "shared service is excluded from dedicated AI routes: " + row);
}
assert.ok(!remote["rule-providers"]["next-rules-ai"], "the independently updated complete provider is retired");
const aiService=ruleIndex("meta-ai",group.ai);
assert.ok(direct < aiService && aiService < domesticIp);
const nativeIndex=ruleIndex("meta-ai-native",group.ai);
assert.ok(domainIndex < nativeIndex && nativeIndex < guard);
const googleIpIndex=ruleIndex("meta-google-ip",group.google);
const claudeInbound=ruleIndex("claude-inbound",group.ai);
assert.ok(domesticIp<claudeInbound && claudeInbound<googleIpIndex);
const aiMicrosoft=rules.indexOf("AND,((RULE-SET,next-rules-meta-ai,no-resolve),(RULE-SET,next-rules-meta-microsoft,no-resolve)),"+group.ai);
assert.ok(direct < aiMicrosoft && aiMicrosoft < ruleIndex("meta-microsoft",group.microsoft));
const voiceMatcher = "AND,((NETWORK,UDP),(RULE-SET,next-rules-voice-port,no-resolve),(RULE-SET,next-rules-ai-voice,no-resolve))";
assert.deepEqual(sourceCache.providers["voice-port"].payload,["DST-PORT,3478"]);
const voiceRule = voiceMatcher + "," + group.ai;
assert.ok(googleIpIndex > rules.indexOf(voiceRule) && rules.indexOf(voiceRule) > domesticIp);
assert.ok(domesticIp < ruleIndex("meta-telegram-service-ip",group.telegram));
assert.ok(!remote["rule-providers"]["next-rules-ai-process"], "process rules come from the complete maintained source");
const voice = remote["rule-providers"]["next-rules-ai-voice"];
assert.equal(voice.type, "http");
assert.equal(voice.behavior, "ipcidr");
assert.equal(voice.url, "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/voice-ip.yaml");
assert.deepEqual(rules.filter(rule => rule.includes("next-rules-ai-voice")), [voiceRule, voiceMatcher + ",REJECT"]);
assert.ok(!remote["rule-providers"]["next-rules-ai-ip"], "the unscoped list is retired");
for (const [name, provider] of Object.entries(remote["rule-providers"])) {
  assert.equal(provider.type,"http");
  assert.equal(provider.proxy, group.default, name + " download uses the explicit proxy");
  assert.equal(provider.interval, 86400);
  const listed = require("../rules/manifest.json").files[name.slice("next-rules-".length)];
  assert.equal(provider.url, listed.url);
  assert.equal(provider.url, "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/" + listed.path);
  assert.equal(provider.path, "./providers/next-rules/" + name.slice("next-rules-".length) + (provider.format==="text"?".txt":".yaml"));
  assert.ok(!Object.hasOwn(provider, "legacyKey"));
  const key = name.slice("next-rules-".length);
  assert.ok(!Object.hasOwn(provider,"payload"));
  assert.ok(rules.some(r=>r.includes("RULE-SET,"+name+",")),name+" is actively referenced");
  assert.ok(!Object.hasOwn(provider, "legacyUrl"), name + " must not expose internal metadata to Mihomo");
}
for (const condition of [voiceRule, "RULE-SET,next-rules-telegram-ip," + group.telegram + ",no-resolve", named("meta-netflix-ip",group.media)]) {
  const index = rules.indexOf(condition);
  assert.ok(domesticIp < index && index < aiIndex, "dedicated IP rules follow domestic address protection: " + condition);
}
// Old DNS dependencies must keep their original definitions. New name collisions
// are allocated independently; the second application must produce exactly the same profile.
const fixtures=require("../test/fixtures/subscriptions.json");
for(const binding of ["dns","sub-rules","sniffer"]) {
  const key="next-rules-ai-domain";
  const input=normalize(base);
  input["proxy-groups"]=[...(input["proxy-groups"]||[]),{name:group.default,type:"select",proxies:[proxies[0].name]}];
  input["rule-providers"]={...fixtures.legacyProvider,[key]:fixtures.collision};
  if(binding==="dns")input.dns={"nameserver-policy":{["rule-set:"+key]:["system"]}};
  if(binding==="sub-rules")input[binding]={sub:["RULE-SET,"+key+",DIRECT"]};
  if(binding==="sniffer")input[binding]={"skip-domain":["rule-set:"+key]};
  const checked=normalize(ctx.main(normalize(input)));
  assert.deepEqual(checked[binding],input[binding]);
  for (const [k,definition] of Object.entries(input["rule-providers"]))
    assert.deepEqual(checked["rule-providers"][k],definition);
  assert.equal(checked["rule-providers"][key+"-2"].url,remote["rule-providers"][key].url);
  assert.deepEqual(normalize(ctx.main(normalize(checked))),checked);
}
const unbound = normalize(ctx.main({...normalize(base),dns:{"nameserver-policy":{"rule-set:next-rules-ai-domain":["system"]}}}));
assert.ok(!unbound["rule-providers"]["next-rules-ai-domain"]);
assert.ok(unbound["rule-providers"]["next-rules-ai-domain-2"]);
console.log("Next-Rules policy checks passed.");
