// Next-Rules 2.7 · Clash Verge Rev 订阅扩展脚本
// DNS、TUN 和 IPv6 沿用订阅与客户端设置。

const POLICY = /* GENERATED POLICY */ null;
const OWNED_GROUPS = new Set(Object.values(POLICY.group));
const AI_DOMAIN_PROVIDER = "next-rules-v2-ai-domain";
const AI_CONTEXT_PROVIDER = "next-rules-v2-ai-context";
const unique = (items) => [...new Set(items.filter(Boolean))];
const asRecord = (value) => value && typeof value === "object" && !Array.isArray(value) ? value : {};
const BLOCKED_TYPES = "Pass|Compatible|Dns|Reject|RejectDrop";
const BLOCKED_NODE_TYPES = new Set(BLOCKED_TYPES.toLowerCase().split("|"));

const METADATA_FILTER = "(?i)(?:^|[|｜]|\\[海外\\])[^A-Za-z0-9㐀-鿿]*(?:官网(?:地址|网址)?|官方(?:网站|网址|频道|群组|交流群)|流量(?:剩余|已用|总量|重置)?|剩余(?:流量)?|可用流量|已用流量|总流量|到期(?:时间|日期)?|过期(?:时间|日期)?|有效期|套餐(?:信息|名称|到期)?|订阅(?:信息|地址|链接|更新)?|(?:下次)?重置(?:时间|日期)?|traffic|remaining(?:[ _-]+traffic)?|expire[sd]?|expiry|quota|bandwidth|subscription|reset|official[ _-]+(?:website|site|channel)|website)(?:$|[\\s:：=|｜0-9-])";
const METADATA_RE = new RegExp(METADATA_FILTER.replace(/^\(\?i\)/, ""), "i");

const LEGACY_GROUPS = new Set([
  "🔍 谷歌服务(含油管) [自选]",
  "🎬 流媒体 [自选]",
  "直连(DIRECT)",
  "禁止广告(REJECT)",
  "🌐 全部节点 [系统]",
  "🌍 其他地区 [系统]",
  "🇺🇸 美国节点 [系统]",
  "🇲🇾 马来西亚节点 [系统]",
  "🇭🇰 香港节点 [系统]",
  "🇯🇵 日本节点 [系统]",
  "🇸🇬 新加坡节点 [系统]",
  "🇩🇪 德国节点 [系统]",
  "🛡️ 故障转移 [系统]",
  "⚖️ 负载均衡 [系统]",
  "🛰️ next-rules 规则下载 [系统]"
]);

function ownedGroupBase(name) {
  if (typeof name !== "string") return null;
  for (const base of [...OWNED_GROUPS, ...LEGACY_GROUPS]) {
    const alias = base + " · Next-Rules";
    if (name === base || name === alias) return base;
    if (name.startsWith(alias + " ") && /^(?:[2-9]|[1-9][0-9]+)$/.test(name.slice(alias.length + 1))) return base;
  }
  return null;
}

const managedGroupName = (name) => ownedGroupBase(name) !== null || LEGACY_GROUPS.has(name);

function retainSubscriptionGroups(config, providers) {
  const existing = Array.isArray(config["proxy-groups"]) ? config["proxy-groups"] : [];
  const managed = new Map(existing
    .filter((group) => group && managedGroupName(group.name))
    .map((group) => [group.name, group]));
  const managedNames = [...managed.keys()].sort((a, b) => b.length - a.length);
  const required = new Set();
  const visited = new WeakSet();

  // 原订阅的链式节点、DNS 出口或其他策略组依赖的已有组保持原样。
  const inspect = (value) => {
    if (typeof value === "string") {
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch (_) { /* 非 URL 编码字符串按原文检查。 */ }
      for (const text of [value, decoded]) {
        let remaining = text;
        // 优先识别完整长名称，避免把带后缀的组误认为另一个同名前缀组。
        for (const name of managedNames) {
          if (remaining.includes(name)) {
            required.add(name);
            remaining = remaining.split(name).join("\0");
          }
        }
      }
    } else if (value && typeof value === "object" && !visited.has(value)) {
      visited.add(value);
      for (const child of Object.values(value)) inspect(child);
    }
  };

  inspect(existing.filter((group) => group && !managedGroupName(group.name)));
  for (const [key, value] of Object.entries(config)) {
    if (!["proxy-groups", "rules", "rule-providers"].includes(key)) inspect(value);
  }
  inspect(Object.fromEntries(Object.entries(providers).filter(([name, definition]) => !isOwnedProvider(name, definition))));
  // 多级依赖一并保留，避免更新后出现找不到策略组或链式连接循环的错误。
  for (const name of required) inspect(managed.get(name));

  return existing.filter((group) => (
    group && (!managedGroupName(group.name) || required.has(group.name))
  ));
}

function allocateGroupNames(config, retainedGroups) {
  const rawNodes = Array.isArray(config.proxies) ? config.proxies : [];
  const occupied = new Set([
    ...rawNodes.filter(Boolean).map((proxy) => proxy.name),
    ...Object.keys(asRecord(config["proxy-providers"])),
    ...retainedGroups.map((group) => group.name)
  ]);
  const names = new Map();
  // 原节点和提供者不改名；仅在重名时为新策略组添加项目后缀。
  for (const base of OWNED_GROUPS) {
    let name = base;
    let suffix = 1;
    while (occupied.has(name)) {
      name = base + " · Next-Rules" + (suffix === 1 ? "" : " " + suffix);
      suffix += 1;
    }
    occupied.add(name);
    names.set(base, name);
  }
  return names;
}

function cachePathKey(path) {
  if (typeof path !== "string") return "";
  const parts = [];
  for (const part of path.replace(/\\/g, "/").toLowerCase().split("/")) {
    if (!part || part === ".") continue;
    if (part === ".." && parts.length && parts[parts.length - 1] !== "..") parts.pop();
    else parts.push(part === ".." ? part : part.replace(/[. ]+$/, ""));
  }
  return parts.join("/");
}

function sameProvider(existing, expected) {
  if (!existing) return false;
  // 相同来源复用缓存，更新脚本时一并去除旧版本的内置副本。
  const keys = (item) => Object.keys(item).filter((key) => !(item.type === "http" && key === "payload"));
  return keys(existing).length === keys(expected).length &&
    keys(expected).every((key) => {
      const value = expected[key];
      if (key === "proxy" && ownedGroupBase(value) && ownedGroupBase(existing[key])) {
        return ownedGroupBase(value) === ownedGroupBase(existing[key]);
      }
      if (!Array.isArray(value)) return existing[key] === value;
      const actual = existing[key];
      return Array.isArray(actual) && actual.length === value.length &&
        value.every((item, index) => item === actual[index]);
    });
}

function isOwnedProvider(name, definition) {
  return Object.entries(POLICY.providers).some(([base, source]) =>
    (name === base || (name.startsWith(base + "-") && /^(?:[2-9]|[1-9][0-9]+)$/.test(name.slice(base.length + 1)))) &&
    sameProvider(definition, providerDefinition(name, source))
  );
}

const providerBase = (name) => name.replace(/-(?:[2-9]|[1-9][0-9]+)$/, "");

function isRetiredProvider(name, definition) {
  const base = providerBase(name);
  const current = POLICY.providers[base];
  const previous = current?.legacyUrl ? {format: current.format, url: current.legacyUrl} : {
    "next-rules-v2-ai": { format: "yaml", url: "https://raw.githubusercontent.com/VPSDance/ai-proxy-rules/main/rules/clash/global.yaml" },
    "next-rules-v2-ai-ip": { format: "text", url: "https://ruleset.skk.moe/Clash/ip/ai.txt" }
  }[base];
  if (!previous || !definition || definition.type !== "http" || definition.behavior !== "classical" ||
      definition.interval !== 86400 ||
      ownedGroupBase(definition.proxy) !== POLICY.group.default ||
      !Object.keys(definition).every(key => ["type", "behavior", "format", "interval", "url", "path", "proxy", "payload"].includes(key))) {
    return false;
  }
  if (base === "next-rules-v2-media-crunchyroll" && definition.format === "text") {
    return (definition.path === "./providers/verified/" + name + ".text" &&
      definition.url === "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/crunchyroll.txt") ||
      (definition.path === "./providers/" + name + ".text" && definition.url === previous.url);
  }
  if (definition.format !== previous.format) return false;
  const filename = name + "." + previous.format;
  if (definition.url === previous.url && definition.path === "./providers/" + filename) return true;
  if (base === AI_DOMAIN_PROVIDER && definition.url === previous.url + "?v=2.5" &&
      definition.path === "./providers/ai-v2.5/" + filename) return true;
  return base === AI_DOMAIN_PROVIDER && definition.url === previous.url + "?v=2.4" &&
    definition.path === "./providers/ai/" + filename;
}

function dropUnusedRetiredProviders(config) {
  const providers = asRecord(config["rule-providers"]);
  const names = Object.keys(providers).filter(name => isRetiredProvider(name, providers[name]));
  if (!names.length) return;
  const used = new Set(), visited = new WeakSet();
  const inspect = value => {
    if (typeof value === "string") {
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch (_) { /* 保留原文。 */ }
      for (const name of names) {
        const matcher = new RegExp("RULE-SET\\s*,\\s*" + name + "(?=\\s*[,)]|\\s*$)|rule-set:\\s*" + name + "(?=[,\\s#]|$)", "i");
        if ([value, decoded].some(text => matcher.test(text))) used.add(name);
      }
    } else if (value && typeof value === "object" && !visited.has(value)) {
      visited.add(value);
      for (const [key, child] of Object.entries(value)) { inspect(key); inspect(child); }
    }
  };
  for (const [key, value] of Object.entries(config)) {
    if (!["rules", "proxy-groups", "rule-providers"].includes(key)) inspect(value);
  }
  for (const [name, definition] of Object.entries(providers)) if (!names.includes(name)) inspect(definition);
  // 原订阅仍有引用时保留；移除没有外部依赖的旧下载项。
  config["rule-providers"] = Object.fromEntries(Object.entries(providers).filter(([name]) => !names.includes(name) || used.has(name)));
}

function ruleProviderRegistry(config, groupNames) {
  const providers = { ...(asRecord(config["rule-providers"])) };
  const occupiedNames = new Map(Object.keys(providers).map((name) => [name.toLowerCase(), name]));
  const paths = [
    ...Object.entries(providers).map(([name, provider]) => [name, cachePathKey(provider && provider.path)]),
    ...Object.values(asRecord(config["proxy-providers"])).map((provider) => [null, cachePathKey(provider && provider.path)])
  ];
  const names = new Map();

  // 原订阅可在 DNS、子规则等位置引用这些规则集。发生冲突时只更改新规则集的名称和缓存路径。
  const add = (base, definition) => {
    for (let suffix = 1; ; suffix += 1) {
      const name = suffix === 1 ? base : base + "-" + suffix;
      const desired = providerDefinition(name, definition, groupNames);
      const occupied = occupiedNames.get(name);
      if (occupied && (occupied !== name || !sameProvider(providers[occupied], desired))) continue;
      const cachePath = cachePathKey(desired.path);
      // 本地脚本无法得知内核工作目录，绝对路径使用相同后缀时也保留原缓存。
      if (cachePath && paths.some(([owner, used]) =>
        owner !== name && (used === cachePath || used.endsWith("/" + cachePath))
      )) continue;
      if (!occupied) {
        occupiedNames.set(name, name);
        if (cachePath) paths.push([name, cachePath]);
      }
      providers[name] = desired;
      names.set(base, name);
      return name;
    }
  };
  return { providers, names, add };
}

function providerDefinition(name, definition, groupNames = new Map()) {
  if (definition.type === "http") {
    // 启动时内核优先读缓存。清单收紧后使用新路径，避免沿用旧条目。
    const {legacyUrl, ...provider} = definition;
    const base = providerBase(name);
    const directory = base === AI_DOMAIN_PROVIDER ? "./providers/ai-v2.7/"
      : base === AI_CONTEXT_PROVIDER ? "./providers/ai/"
      : legacyUrl ? "./providers/verified/" : "./providers/";
    return { ...provider, proxy: groupNames.get(provider.proxy) || provider.proxy, path: directory + name + "." + provider.format };
  }
  return { ...definition, payload: [...definition.payload] };
}

function buildGroups(groupNames, inlineNodes, providerNames = []) {
  const g = POLICY.group;
  const nameOf = (name) => groupNames.get(name) || name;
  const auto = nameOf(g.auto);
  const source = {
    "exclude-filter": METADATA_FILTER
  };
  // 远程入口从面板订阅读取节点。本地入口筛选内嵌节点，并沿用原来的节点提供者。
  if (inlineNodes === undefined) source["include-all"] = true;
  if (providerNames.length) source.use = providerNames;

  function selector(base, manualDirect, preferred = auto) {
    return {
      name: nameOf(base),
      type: "select",
      "default-selected": preferred,
      "empty-fallback": "REJECT",
      ...source,
      "exclude-type": manualDirect ? BLOCKED_TYPES : "Direct|" + BLOCKED_TYPES,
      // V3 removes empty auto groups and adds DIRECT to empty selectors.
      // Keep a built-in refusal before any manual direct option. Mihomo's
      // exclude-type hides it on panels that expand include-all themselves.
      proxies: unique([preferred, auto, ...(inlineNodes === undefined ? ["REJECT"] : []), ...(manualDirect ? ["DIRECT"] : []), ...(inlineNodes || [])])
    };
  }

  const autoGroup = {
    name: auto,
    type: "url-test",
    "empty-fallback": "REJECT",
    ...source,
    "exclude-type": "Direct|" + BLOCKED_TYPES,
    url: "https://cp.cloudflare.com/generate_204",
    interval: 300,
    tolerance: 50,
    lazy: true
  };
  if (inlineNodes !== undefined && (inlineNodes.length || !providerNames.length)) {
    autoGroup.proxies = inlineNodes.length ? inlineNodes : ["REJECT"];
  }

  return [
    selector(g.default, false),
    ...[g.ai, g.google, g.youtube, g.media, g.mediaAsia, g.telegram, g.microsoft, g.apple, g.crypto, g.software]
      .map((base) => selector(base, true, base === g.youtube ? nameOf(g.google) : auto)),
    autoGroup,
    { name: nameOf(g.ads), type: "select", proxies: ["REJECT", "DIRECT"] }
  ];
}

function ruleTokens(condition, providerNames) {
  const fields = condition.split(",");
  if (fields[0] === "RULE-SET") fields[1] = providerNames.get(fields[1]) || fields[1];
  return fields;
}

function matcher(conditions, providerNames) {
  return "AND,(" + conditions.map(condition => "(" + ruleTokens(condition, providerNames).join(",") + ")").join(",") + ")";
}

function renderRules(providerNames, groupNames) {
  const result = [];
  for (const [condition, base, guard] of POLICY.routes) {
    const target = groupNames.get(base) || base;
    if (Array.isArray(condition)) {
      result.push(matcher(condition, providerNames) + "," + target);
    } else {
      const fields = ruleTokens(condition, providerNames);
      fields.splice(Math.min(fields.length, 2), 0, target);
      result.push(fields.join(","));
    }
    // 节点不支持 UDP 时内核会继续匹配，因此在同一条件下拒绝该请求。
    if (guard) result.push(matcher(unique(["NETWORK,UDP", ...[].concat(condition)]), providerNames) + ",REJECT");
  }
  return result;
}

function remoteFragment() {
  const groupNames = new Map();
  const registry = ruleProviderRegistry({}, groupNames);
  for (const [name, definition] of Object.entries(POLICY.providers)) registry.add(name, definition);
  return {
    "rule-providers": registry.providers,
    "proxy-groups": buildGroups(groupNames),
    rules: renderRules(new Map(), groupNames)
  };
}

function main(config) {
  if (!config || typeof config !== "object" || Array.isArray(config)) return config;
  dropUnusedRetiredProviders(config);
  const inlineNodes = Array.isArray(config.proxies)
    ? config.proxies.filter((node) => (
      node && typeof node.name === "string" &&
      !METADATA_RE.test(node.name) &&
      !BLOCKED_NODE_TYPES.has(String(node.type || "").toLowerCase())
    )).map((node) => node.name)
    : [];
  const providerNames = Object.keys(asRecord(config["proxy-providers"]));
  const retained = retainSubscriptionGroups(config, asRecord(config["rule-providers"]));
  const groupNames = allocateGroupNames(config, retained);
  const registry = ruleProviderRegistry(config, groupNames);
  for (const [name, definition] of Object.entries(POLICY.providers)) registry.add(name, definition);

  config["proxy-groups"] = [...buildGroups(groupNames, inlineNodes, providerNames), ...retained];
  config["rule-providers"] = registry.providers;
  config.rules = renderRules(registry.names, groupNames);
  return config;
}
