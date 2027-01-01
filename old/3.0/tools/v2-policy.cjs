const group = {
  auto: "♻️ 自动选择 [系统]",
  default: "🚀 默认代理 [自选]",
  ai: "🤖 AI服务 [自选]",
  google: "🔍 谷歌服务 [自选]",
  youtube: "📺 YouTube [自选]",
  media: "🎬 全球流媒体 [自选]",
  mediaAsia: "🌏 亚太流媒体 [自选]",
  telegram: "💬 电报专用 [自选]",
  microsoft: "Ⓜ️ 微软服务 [自选]",
  apple: "🍎 苹果服务 [自选]",
  crypto: "💰 币圈专用 [自选]",
  software: "🖥️ 软件分流 [自选]",
  ads: "🛑 广告拦截 [系统]"
};

const prefix = "next-rules-v2-";
const aiCategories = ["openai", "anthropic", "google-gemini", "cursor", "github-copilot", "perplexity", "poe", "windsurf", "elevenlabs"];
const cache = require("./provider-data.cjs");
const media = require("../v2/data/media-platforms.json");
// 客户端通过默认代理下载远程规则集。interval 使用秒，86400 秒即 24 小时。
const http = (source) => ({
  type: "http", behavior: source.behavior, format: source.format, url: source.url,
  interval: 86400, proxy: group.default,
  ...(source.legacyUrl ? {legacyUrl: source.legacyUrl} : {}),
  ...(source["path-in-bundle"] ? {"path-in-bundle": source["path-in-bundle"]} : {})
});
const providers = Object.fromEntries(Object.entries(cache.providers)
  .filter(([, item]) => item.payload.length)
  .map(([id, item]) => [prefix + id, http(item)]));
// 首次启动可能还没有缓存。把内核分类未覆盖的 AI 域名作为备用名单，
// 下载成功后由内核使用完整的远程名单。
const nativeAI = new Set(require("../v2/data/ai-native.json"));
providers[prefix + "ai-domain"].payload =
  cache.providers["ai-domain"].payload.filter(row => !nativeAI.has(row));
if (providers[prefix + "ai-regex"]) {
  providers[prefix + "ai-regex"].payload = cache.providers["ai-regex"].payload;
}
// 只有已核准的媒体域名会进入启动名单。进程与网络条件只从远程文件加载。
for (const item of [...media.global, ...media.apac].filter(item => item.url)) {
  const id = "media-" + item.id;
  const key = providers[prefix + id + "-domain"] ? id + "-domain" : id;
  providers[prefix + key].payload = cache.providers[key].payload.filter(row => /^DOMAIN(?:-SUFFIX)?,/.test(row));
}
providers[prefix + "software"] = {
  type: "inline", behavior: "classical",
  payload: ["Discord", "Steam", "EpicGames", "WhatsApp"].map((name) => "PROCESS-NAME-WILDCARD,*" + name + "*")
};
// 即使上游以后增加了 IP 条件，分流也只使用已知的目标地址。
const use = (id) => "RULE-SET," + prefix + id + ",no-resolve";
function mediaRoutes(items, target, full = false) {
  return items.flatMap((item) => {
    const id = "media-" + item.id;
    const split = providers[prefix + id + "-domain"];
    if (full && !split) return [];
    const condition = item.geosite ? "GEOSITE," + item.geosite : use(!full && split ? id + "-domain" : id);
    const conditions = [condition, ...(item.excludeSuffixes || []).map((domain) => "NOT,((DOMAIN-SUFFIX," + domain + "))")];
    return [[conditions.length === 1 ? condition : conditions, target, true]];
  });
}

// 按顺序匹配域名、已知地址和应用进程。条件末尾的 true 会让生成器补上 UDP 拒绝规则。
const routes = [
  ["GEOIP,private,no-resolve", "DIRECT"],
  // 只处理国内分类中可识别的 UDP STUN 请求，减少 WebRTC 暴露本地出口的风险。
  // 同端口的其他应用和 Google STUN 继续按后面的规则分流。
  [["NETWORK,UDP", "GEOSITE,CN", "OR,((GEOSITE,category-stun),(DOMAIN-REGEX,(?i)^(?:[a-z0-9-]+\\.)*stun[0-9]*\\.))"], group.default, true],
  [["NETWORK,UDP", use("meta-cn"), "OR,((GEOSITE,category-stun),(DOMAIN-REGEX,(?i)^(?:[a-z0-9-]+\\.)*stun[0-9]*\\.))"], group.default, true],
  ["GEOSITE,private", "DIRECT"],
  ["GEOSITE,category-ads-all", group.ads],
  [use("meta-ads"), group.ads],
  // 同步后的 AI 域名名单优先于通用分类。
  [use("ai-domain"), group.ai, true],
  // 这两个域名在远程名单下载前也走 AI 组。
  ...["grokusercontent.com", "spacexsi.com"].map(host => ["DOMAIN-SUFFIX," + host, group.ai, true]),
  // 用客户端的服务分类补充识别常用海外 AI 应用。
  ...aiCategories
    .map(category => ["GEOSITE," + category, group.ai, true]),
  [use("meta-ai-native"), group.ai, true],
  ...mediaRoutes(media.apac.filter((item) => item.beforeCN), group.mediaAsia),
  ["GEOSITE,apple-cn", "DIRECT"],
  ["GEOSITE,microsoft@cn", "DIRECT"],
  ["GEOSITE,steam@cn", "DIRECT"],
  ["DOMAIN-SUFFIX,aicoinstorge.com", group.crypto, true],
  ["GEOSITE,CN", "DIRECT"],
  [use("meta-cn"), "DIRECT"],
  ["DOMAIN-SUFFIX,ku6.com", "DIRECT"],
  ...(providers[prefix + "ai-regex"] ? [[use("ai-regex"), group.ai, true]] : []),
  ["GEOSITE,youtube", group.youtube, true],
  [use("meta-youtube"), group.youtube, true],
  ["GEOSITE,google", group.google, true],
  [use("meta-google"), group.google, true],
  ...["solscan.io", "dydx.trade", "aicoin.com", "bitmart.com"].map(host => ["DOMAIN-SUFFIX," + host, group.crypto, true]),
  [use("crypto"), group.crypto, true],
  ["GEOSITE,category-cryptocurrency", group.crypto, true],
  // 先匹配地区版，再匹配全球平台。Apple TV+ 优先于通用苹果服务。
  ...mediaRoutes(media.apac.filter((item) => !item.beforeCN), group.mediaAsia),
  [use("meta-media-apac"), group.mediaAsia, true],
  ...mediaRoutes(media.global, group.media),
  [use("meta-media-global"), group.media, true],
  ["GEOSITE,apple", group.apple, true],
  [use("meta-apple"), group.apple, true],
  ["GEOSITE,telegram", group.telegram, true],
  [use("meta-telegram"), group.telegram, true],
  // 微软域名同时命中海外 AI 分类时走 AI 组。
  [["GEOSITE,category-ai-!cn", "GEOSITE,microsoft"], group.ai, true],
  [[use("meta-ai"), "GEOSITE,microsoft"], group.ai, true],
  ["GEOSITE,microsoft", group.microsoft, true],
  [use("meta-microsoft"), group.microsoft, true],
  // 继续识别其他海外 AI 域名，排除素材平台和客服平台。
  [["GEOSITE,category-ai-!cn", "NOT,((GEOSITE,envato))", "NOT,((GEOSITE,liveperson))"], group.ai, true],
  [use("meta-ai"), group.ai, true],
  // 域名未命中时才检查已有地址。首装没有缓存时，用构建时算出的重叠网段保护国内连接。
  ...require("../v2/data/cn-conflicts.json").map(net => [(net.includes(":") ? "IP-CIDR6," : "IP-CIDR,") + net + ",no-resolve", "DIRECT"]),
  [use("meta-cn-ip"), "DIRECT"],
  ["GEOIP,CN,no-resolve", "DIRECT"],
  [["NETWORK,UDP", "DST-PORT,3478", use("ai-voice")], group.ai, true],
  [use("telegram-ip"), group.telegram, true],
  ["GEOIP,telegram,no-resolve", group.telegram, true],
  ...media.global.filter(item => item.geoip).map(item => ["GEOIP," + item.geoip + ",no-resolve", group.media, true]),
  [use("meta-netflix-ip"), group.media, true],
  ["GEOIP,google,no-resolve", group.google, true],
  [use("meta-google-ip"), group.google, true],
  ["DOMAIN,api.gateio.ws", group.crypto, true],
  [use("meta-software"), group.software, true],
  // 尚未归类的连接再按 AI、流媒体补充名单和软件进程匹配。
  [use("ai-context"), group.ai, true],
  ...mediaRoutes(media.apac.filter((item) => item.url), group.mediaAsia, true),
  ...mediaRoutes(media.global.filter((item) => item.url), group.media, true),
  [use("software"), group.software, true],
  ["NETWORK,UDP", group.default],
  ["NETWORK,UDP", "REJECT"],
  ["MATCH", group.default]
];

module.exports = { version: "3.0", group, providers, routes };
