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

const prefix = "next-rules-";
// 生成模板只读固定接口。上游名单的内容、顺序和条数都不会写入模板。
const definitions = require("../config/provider-contract.json");
// 客户端通过默认代理下载远程规则集。interval 使用秒，86400 秒即 24 小时。
const http = (source) => ({
  type: "http", behavior: source.behavior, format: source.format, url: source.url,
  interval: 86400, proxy: group.default,
  ...(source["path-in-bundle"] ? {"path-in-bundle": source["path-in-bundle"]} : {})
});
const providers = Object.fromEntries(Object.entries(definitions)
  .map(([id, item]) => [prefix + id, http(item)]));
// 只保留规则集的用途和先后顺序。域名、网段、进程及分类条件均由远端提供。
const use = (id) => "RULE-SET," + prefix + id + ",no-resolve";
const via = (key, target) => [use(key), target, true];
// 两份独立下载的检查表只阻止错误回落。任一新表命中，旧缓存都不能放行。
const stops = ["ai-stop","ai-check"];
const routes = [
  [use("local-ip"), "DIRECT"],
  ...["meta-cn","extra-cn"].flatMap(region => ["meta-stun","stun-pattern"].map(stun =>
    [["NETWORK,UDP", use(region), use(stun)], group.default, true])),
  [use("local-host"), "DIRECT"],
  [use("meta-ads"), group.ads],
  [use("extra-ads"), group.ads],
  via("ai-domain", group.ai),
  via("meta-ai-native", group.ai),
  // 已确认的海外 AI 仍走 AI 组，国内 AI 不在检查范围内。
  ...stops.map(id => [[use("meta-ai"),use(id)], group.ai, true]),
  ...stops.map(id => [use(id), "REJECT"]),
  via("meta-apac-priority", group.mediaAsia),
  [use("meta-cn-priority"), "DIRECT"],
  via("crypto-priority", group.crypto),
  [use("priority-guard"), "REJECT"],
  // 主表和保护表同时缺失时，用已核实的服务补充名单防止误直连。
  via("extra-ai-native", group.ai),
  [[use("extra-media-apac"),use("meta-media-apac")], group.mediaAsia, true],
  [[use("crypto-late"),use("crypto")], group.crypto, true],
  via("ai-regex", group.ai),
  [use("meta-cn"), "DIRECT"],
  [use("extra-cn"), "DIRECT"],
  via("meta-youtube", group.youtube),
  via("meta-google", group.google),
  via("extra-google", group.google),
  via("crypto", group.crypto),
  ...["media-linetv-domain", "media-friday", "media-hulujp", "meta-media-apac", "extra-media-apac"]
    .map(id => via(id, group.mediaAsia)),
  ...["media-channel4","media-itv","media-fubo","media-crunchyroll","meta-media-global","extra-media-global"]
    .map(id => via(id, group.media)),
  via("meta-apple", group.apple),
  via("meta-telegram", group.telegram),
  [["meta-ai","meta-microsoft"].map(use), group.ai, true],
  via("meta-microsoft", group.microsoft),
  via("extra-microsoft", group.microsoft),
  via("meta-ai", group.ai),
  [use("meta-cn-ip"), "DIRECT"],
  [["NETWORK,UDP", use("voice-port"), use("ai-voice")], group.ai, true],
  via("telegram-ip", group.telegram),
  via("meta-telegram-service-ip", group.telegram),
  via("meta-netflix-ip", group.media),
  via("claude-inbound", group.ai),
  via("meta-google-ip", group.google),
  via("crypto-late", group.crypto),
  via("meta-software", group.software),
  via("ai-context", group.ai),
  via("media-linetv", group.mediaAsia),
  via("software", group.software),
  via("default-traffic", group.default),
  ["MATCH", "REJECT"]
];

module.exports = { version: "3.1", group, providers, routes };
