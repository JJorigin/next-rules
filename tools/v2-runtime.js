// Next-Rules 3.0 · Clash Verge Rev 订阅扩展脚本
// 右键节点订阅，打开「扩展脚本」，粘贴完整脚本并保存。刷新订阅后使用「规则」模式。
// 3X-UI 和妙妙屋 X 共用 next-rules.yaml。若主控已下发 Next-Rules，请跳过本地脚本。
// 脚本会替换原订阅的分流规则。远程名单可自动更新，升级脚本需重新粘贴。
// DNS、TUN 和 IPv6 沿用订阅与客户端设置。
// 由 JJorigin 维护 · https://github.com/JJorigin/next-rules

const POLICY = /* GENERATED POLICY */ null;
const OWNED_GROUPS = new Set(Object.values(POLICY.group));
const AI_DOMAIN_PROVIDER = "next-rules-v2-ai-domain";
const AI_CONTEXT_PROVIDER = "next-rules-v2-ai-context";
const unique = (items) => [...new Set(items.filter(Boolean))];
const asRecord = (value) => value && typeof value === "object" && !Array.isArray(value) ? value : {};
// 排除拒绝连接等特殊选项，避免把它们当作代理节点。
const BLOCKED_TYPES = "Pass|Compatible|Dns|Reject|RejectDrop";
const BLOCKED_NODE_TYPES = new Set(BLOCKED_TYPES.toLowerCase().split("|"));

// 有些订阅把剩余流量、到期日期等提示放在节点列表里。选线路时跳过这些提示。
const METADATA_FILTER = "(?i)(?:^|[|｜]|\\[海外\\])[^A-Za-z0-9㐀-鿿]*(?:官网(?:地址|网址)?|官方(?:网站|网址|频道|群组|交流群)|流量(?:剩余|已用|总量|重置)?|剩余(?:流量)?|可用流量|已用流量|总流量|到期(?:时间|日期)?|过期(?:时间|日期)?|有效期|套餐(?:信息|名称|到期)?|订阅(?:信息|地址|链接|更新)?|(?:下次)?重置(?:时间|日期)?|traffic|remaining(?:[ _-]+traffic)?|expire[sd]?|expiry|quota|bandwidth|subscription|reset|official[ _-]+(?:website|site|channel)|website)(?:$|[\\s:：=|｜0-9-])";
const METADATA_RE = new RegExp(METADATA_FILTER.replace(/^\(\?i\)/, ""), "i");

// 这些是旧版组名。升级时只保留其他配置仍在使用的旧组。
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

  // 检查原订阅的链式代理、DNS 和其他策略组还用到了哪些组。
  const inspect = (value) => {
    if (typeof value === "string") {
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch (_) { /* 非 URL 编码字符串按原文检查。 */ }
      for (const text of [value, decoded]) {
        let remaining = text;
        // 先找长名称，避免同名组的编号被忽略。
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
  // 如果保留的组还引用了其他组，也要把它们一起保留下来。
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
  // 遇到重名，只给新增的策略组加上 Next-Rules 后缀。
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

// 统一路径写法，避免两个规则集误用同一个缓存文件。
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
  // 比较远程规则集时忽略内置备用名单，这份名单会随脚本升级而变化。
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

// 下列旧网址只用来识别旧版规则集。
function isRetiredProvider(name, definition) {
  const base = providerBase(name);
  const current = POLICY.providers[base];
  if (base === "next-rules-v2-telegram-ip" && definition?.type === "http" && definition.format === "mrs") {
    return sameProvider(definition, {type:"http",behavior:"ipcidr",format:"mrs",interval:86400,
      proxy: POLICY.group.default, url:"https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geoip/telegram.mrs",
      "path-in-bundle":"geo/geoip/telegram.mrs",path:"./providers/"+name+".mrs"});
  }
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
  if (base === AI_CONTEXT_PROVIDER && definition.url === previous.url + "?v=2.4" &&
      definition.path === "./providers/ai/" + filename) return true;
  if (base === "next-rules-v2-crypto" && definition.url === current.url.split("?")[0] &&
      definition.path === "./providers/verified/" + filename) return true;
  if (base === AI_DOMAIN_PROVIDER && definition.url === previous.url + "?v=2.7" &&
      definition.path === "./providers/ai-v2.7/" + filename) return true;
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
  // 只移除原订阅已不再使用的旧规则集。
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

  // 若原订阅已占用名称或缓存路径，给新规则集另取名称，避免影响原有 DNS 和子规则。
  const add = (base, definition) => {
    for (let suffix = 1; ; suffix += 1) {
      const name = suffix === 1 ? base : base + "-" + suffix;
      const desired = providerDefinition(name, definition, groupNames);
      const occupied = occupiedNames.get(name);
      if (occupied && (occupied !== name || !sameProvider(providers[occupied], desired))) continue;
      const cachePath = cachePathKey(desired.path);
      // 无法确定工作目录时，完整路径和相对路径结尾相同也视为冲突。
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
    // 部分规则集已更换来源或缩小范围。分开存放缓存，避免启动时读回旧名单。
    const {legacyUrl, ...provider} = definition;
    const base = providerBase(name);
    const directory = base === AI_DOMAIN_PROVIDER ? "./providers/ai-v3.0/"
      : base === AI_CONTEXT_PROVIDER || base === "next-rules-v2-crypto" ? "./providers/verified-v3.0/"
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
  // 远程模板使用主控下发的节点。本地脚本读取订阅内的节点和外部节点列表。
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
      // 妙妙屋 X 可能移除没有节点的自动选择组。把 REJECT 排在 DIRECT 前，
      // 避免空组默认直连。手动选择的 DIRECT 仍可使用。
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
    // 规则末尾的 true 表示要补一条 UDP 拒绝规则。
    // 如果节点不支持 UDP，就拒绝这类请求，避免它改走后面的线路。
    if (guard) result.push(matcher(unique(["NETWORK,UDP", ...[].concat(condition)]), providerNames) + ",REJECT");
  }
  return result;
}

// 生成主控使用的 YAML 时，只输出规则集、策略组和分流规则。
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

// Clash Verge Rev 从这里应用本地脚本，保留节点和网络设置，替换分流规则。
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
