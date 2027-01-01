
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const policy = require("./v2-policy.cjs");
const media = require("../v2/data/media-platforms.json");

// 两种接入方式共用说明。注释跟随规则名称或匹配条件，增删名单时无需调整行号。
const groupNotes = {
  auto: "按连通性和延迟自动选节点。测速间隔为 5 分钟，组闲置时可暂停测速。",
  default: "未匹配其他规则的连接走这里。下载远程规则集也使用这个组。",
  ai: "ChatGPT、Claude、Gemini、Cursor 等。需要固定出口时，手动选一个节点。",
  google: "Google 搜索、Gmail 和 Google 账号登录。YouTube 调用的 Google 登录页也走这个组。",
  youtube: "视频、缩略图和 YouTube Music 默认跟随谷歌服务，也可单独选节点。",
  media: "Netflix、Disney+、HBO Max、Prime Video、Apple TV+、Spotify、Twitch 等共用所选线路。",
  mediaAsia: "香港的 Viu、台湾的动画疯、日本的 ABEMA 等共用所选线路。观看地区限定内容时，请选当地节点。",
  telegram: "Telegram 客户端、网页版、t.me 链接和已收录的服务地址。",
  microsoft: "Microsoft 365、Outlook、OneDrive 等。已识别的国内服务直连，Copilot 等走 AI 组。",
  apple: "iCloud 等苹果服务。已识别的中国区服务直连，Apple TV+ 走全球流媒体组。",
  crypto: "已收录的交易所和行情服务，如 Binance、OKX、Bybit、Coinbase、Gate 和 AiCoin。",
  software: "按常用域名和进程识别 Steam、Discord、Epic Games 和 WhatsApp。已按网站或地址分流的连接不受影响。",
  ads: "默认用 REJECT 拦截广告。选 DIRECT 会放行并直连已收录的广告请求。"
};
const providerNotes = {
  "ai-context": "按应用进程和网络地址补充识别 AI 服务。已命中国内直连规则的连接会跳过这一步。",
  "ai-domain": "AI 网站和接口的域名。下方 payload 是启动时的备用名单，完整名单由客户端下载。",
  "ai-regex": "根据域名的命名规律补充识别 AI 服务，已直连的国内域名不受影响。",
  "ai-voice": "ChatGPT 语音。只匹配发往名单内地址、目标端口为 3478 的 UDP 请求。",
  crypto: "补充币圈服务的域名，与客户端的币圈分类一起使用。",
  software: "应用名称写在本文件中，随主配置更新。使用 FlClash Windows 时请开启「查找进程」。",
  "telegram-ip": "Telegram 官方公布并经 MetaCubeX 核对的服务地址。",
  "meta-cn": "国内网站和已识别的中国区服务直连。",
  "meta-cn-ip": "域名未匹配、目标地址已知时，国内地址优先直连。",
  "meta-ads": "广告域名。是否拦截由广告拦截组决定。",
  "meta-ai-native": "补充识别常用海外 AI 产品和接口。",
  "meta-ai": "其他海外 AI 服务。已匹配的国内服务仍直连。",
  "meta-apple": "苹果服务。Apple TV+ 在流媒体组中单独识别。",
  "meta-microsoft": "微软服务。AI 服务和已识别的中国区服务优先。",
  "meta-youtube": "视频和缩略图。优先于通用 Google 域名。",
  "meta-google": "Google 搜索、登录和其他服务。",
  "meta-google-ip": "无法按域名识别时，补充匹配 Google 地址。",
  "meta-software": "Steam、Discord、Epic Games 和 WhatsApp 的常用服务域名。",
  "meta-telegram": "Telegram 网站、短链接和服务域名。",
  "meta-netflix-ip": "无法按域名识别时，补充匹配 Netflix 地址。",
  "meta-media-global": "全球流媒体服务域名，包含 Apple TV+。",
  "meta-media-apac": "亚太流媒体服务域名，同组内共用线路。"
};
for (const item of [...media.global, ...media.apac]) {
  if (!item.id) continue;
  const id = "media-" + item.id;
  const split = policy.providers["next-rules-v2-" + id + "-domain"];
  const label = item.name.replace(/\s+/g, " ").trim();
  const subject = /[a-z0-9]$/i.test(label) ? label + " " : label;
  providerNotes[id] = subject + (split ? "的补充规则，可按应用进程识别。" : "的播放和服务域名。");
  if (split) providerNotes[id + "-domain"] = subject + "的域名，优先于进程匹配。";
}
const sections = {
  group: "策略组 · 在客户端选择线路。DIRECT 表示直连，REJECT 表示拒绝连接。",
  providers: "规则集 · 客户端通过默认代理检查远程名单更新，间隔为 24 小时（86400 秒）。内置备用名单只覆盖部分服务。",
  routes: "分流顺序 · 从上往下匹配。先命中的规则决定出口，策略组在界面上的排列顺序不影响分流。"
};
const routeNotes = {
  "GEOIP,private": "局域网设备使用的私有地址直接连接。",
  "NETWORK,UDP+GEOSITE,CN": "把部分国内 STUN 请求交给默认代理，减少网页通话通过 WebRTC 暴露本地出口的风险。",
  "GEOSITE,private": "局域网域名直连，广告请求交给广告拦截组。",
  "RULE-SET,next-rules-v2-ai-domain": "先匹配 AI 名单和常用 AI 服务的域名，再判断国内通用域名。",
  "GEOSITE,niconico": "先识别 niconico、哔哩哔哩国际版和爱奇艺国际版，交给亚太流媒体组。",
  "GEOSITE,apple-cn": "苹果、微软和 Steam 已收录的中国区服务直连。",
  "DOMAIN-SUFFIX,aicoinstorge.com": "优先把这个域名及其子域名交给币圈组，避免命中后面的国内直连规则。",
  "GEOSITE,CN": "前面没有匹配的域名，如果在国内名单中就直连。",
  "GEOSITE,youtube": "先匹配 YouTube，再匹配 Google。这样视频可以单独选线，Google 账号登录仍走谷歌服务组。",
  "DOMAIN-SUFFIX,solscan.io": "先检查单独列出的币圈网站，再检查补充名单和客户端的币圈分类。",
  "GEOSITE,mytvsuper": "先识别亚太平台，避免地区版和全球版混用线路。",
  "GEOSITE,netflix": "全球流媒体。Apple TV+ 在这里匹配，优先于后面的苹果服务。",
  "GEOSITE,apple": "其他苹果服务和 Telegram 域名各走自己的组。",
  "GEOSITE,category-ai-!cn+GEOSITE,microsoft": "同时属于微软和海外 AI 的域名优先走 AI 组，其他微软域名走微软服务组。",
  "GEOSITE,category-ai-!cn": "补充识别海外 AI 域名，排除 Envato 素材平台和 LivePerson 客服平台。",
  "NETWORK,UDP+RULE-SET,next-rules-v2-meta-cn": "远程国内名单也使用这项 STUN 保护。",
  "NETWORK,UDP+DST-PORT,3478": "按已有目标 IP 匹配 ChatGPT 语音、Telegram、Netflix 和 Google。no-resolve 表示匹配时不额外查询 DNS。",
  "GEOIP,CN": "如果前面的规则都没匹配，且已知目标 IP 属于中国大陆，就直接连接。",
  "RULE-SET,next-rules-v2-ai-context": "最后按补充名单和应用进程分流，避免软件进程抢先匹配国内请求。",
  "NETWORK,UDP": "其余连接走默认代理。若所选节点不支持 UDP，拒绝该 UDP 请求。"
};
const providerNote = name => providerNotes[name.replace(/^next-rules-v2-/, "")];
const ruleNotes = policy.routes.map(([condition, target]) => {
  if (target === "REJECT") return null;
  const [first, second] = Array.isArray(condition) ? condition : [condition];
  const key = first.replace(/,no-resolve$/, "");
  return (second && routeNotes[key + "+" + second.replace(/,no-resolve$/, "")]) || routeNotes[key];
});

// 只插入整行注释，保留原有的数据、缩进和匹配顺序。
function annotatedPolicy() {
  let index = 0;
  const result = JSON.stringify(policy, null, 2).split("\n").map(line => {
    const key = /^  "([^"]+)":/.exec(line)?.[1];
    if (sections[key]) {
      const hint = key === "routes"
        ? "  // 每条规则依次写匹配条件和处理方式。末尾有 true 时，若节点不支持 UDP，就拒绝该 UDP 请求，避免改走其他线路。\n"
        : "";
      return "  // " + sections[key] + "\n" + hint + line;
    }
    const field = /^    "([^"]+)":/.exec(line)?.[1];
    const note = line === "    [" ? ruleNotes[index++] : field && (groupNotes[field] || providerNote(field));
    return note ? "    // " + note + "\n" + line : line;
  });
  assert.equal(index, policy.routes.length, "route comments out of sync");
  return result.join("\n");
}

const root = path.resolve(__dirname, "..");
const template = fs.readFileSync(path.join(__dirname, "v2-runtime.js"), "utf8");
const script = template.replace("/* GENERATED POLICY */ null", annotatedPolicy);
assert.notEqual(script, template, "missing policy marker");

const sandbox = vm.createContext({});
vm.runInContext(script, sandbox, { filename: "next-rules.js" });
const fragment = vm.runInContext("remoteFragment()", sandbox);
const notesByGroup = new Map(Object.entries(policy.group).map(([key, name]) => [name, groupNotes[key]]));
// 带 UDP 保护的条件会生成两条规则，说明只放在第一条前面。
const yamlRuleNotes = policy.routes.flatMap(([, , guard], i) => guard ? [ruleNotes[i], null] : [ruleNotes[i]]);
assert.equal(yamlRuleNotes.length, fragment.rules.length, "YAML route comments out of sync");
const yamlNote = text => text ? "  # " + text + "\n" : "";

const yamlScalar = JSON.stringify;
function fields(record, indentation) {
  return Object.entries(record).map(([key, value]) => {
    const label = indentation + (/^[\w-]+$/.test(key) ? key : yamlScalar(key)) + ":";
    if (key === "payload") {
      return label + "\n" + value.map((item) => indentation + "  - " + yamlScalar(item)).join("\n");
    }
    if (value && typeof value === "object" && !Array.isArray(value) && Object.keys(value).length) {
      return label + "\n" + fields(value, indentation + "  ");
    }
    return label + " " + yamlScalar(value);
  }).join("\n");
}
const yaml = [
  "# Next-Rules " + policy.version + " · 3X-UI 和妙妙屋 X 共用的远程下发规则",
  "# 3X-UI 在订阅设置中启用路由，将本文件链接填入「全局路由规则」。",
  "# 妙妙屋 X 打开「模板管理」→「新建模板」，选择「Clash (.yaml)」→「链接」。",
  "# 将本文件地址粘贴到「模板链接」，「模板名称」填 Next-Rules.yaml，点击「导入并创建」。",
  "# 返回列表，点击模板行的 ☆ 设为默认，确认出现「默认」标签。仅供单个订阅使用时可单独指定模板。",
  "# 客户端请导入主控生成的完整订阅，无需再叠加 Next-Rules 本地脚本。",
  "# DNS、TUN 和 IPv6 沿用订阅与客户端设置。",
  "# 由 JJorigin 维护 · https://github.com/JJorigin/next-rules",
  "",
  "# " + sections.providers,
  "# 名单更新不会改变策略组或规则顺序。升级主模板后，请刷新客户端订阅。",
  "rule-providers:",
  ...Object.entries(fragment["rule-providers"]).map(([name, item]) => yamlNote(providerNote(name)) + "  " + name + ":\n" + fields(item, "    ")),
  "",
  "# " + sections.group,
  "# 节点来自主控下发的订阅。若只看到 REJECT，请先检查订阅中是否有可用节点。",
  "proxy-groups:",
  ...fragment["proxy-groups"].map(({ name, ...item }) => yamlNote(notesByGroup.get(name)) + "  - name: " + yamlScalar(name) + "\n" + fields(item, "    ")),
  "",
  "# " + sections.routes,
  "# 若节点不支持 UDP，紧随其后的 REJECT 会拦下相同的 UDP 请求，避免改走其他出口。",
  "rules:",
  ...fragment.rules.map((rule, i) => yamlNote(yamlRuleNotes[i]) + "  - " + yamlScalar(rule)),
  ""
].join("\n");

const mediaGuide = [
  "# 流媒体平台",
  "",
  "全球流媒体和亚太流媒体可以分别选择自动选择、具体节点或 DIRECT（直连）。一个组内的服务共用该组当前的选择。观看不同地区限定的内容时，需要选择相应地区可用的线路。",
  "",
  "YouTube 使用独立策略组，默认跟随 Google。TikTok 沿用常规规则，不设置专用分流。",
  "",
  "Netflix、Disney+、HBO / Max 等跨地区平台归入全球流媒体。Hulu 日本站等独立地区服务归入亚太流媒体。",
  "",
  "以下为当前配置明确接入的平台。服务的账号登录、支付及共享依赖可能由其他规则处理。",
  "",
  "## 全球流媒体",
  "",
  ...media.global.map((item) => "- " + item.name),
  "",
  "## 亚太流媒体",
  "",
  "| 地区 | 平台 |",
  "| --- | --- |",
  ...media.apac.map((item) => "| " + item.region + " | " + item.name + " |"),
  "",
  "客户端的服务分类数据库和外部规则集更新后，具体收录的地址也会随之变化。",
  ""
].join("\n");

for (const [file, expected] of [
  ["next-rules.yaml", yaml], ["next-rules.js", script], ["MEDIA.md", mediaGuide],
  ["v2/next-rules.yaml", yaml], ["v2/next-rules.js", script], ["v2/MEDIA.md", mediaGuide],
  ["rules/next-rules.yaml", yaml], ["rules/next-rules.js", script]
]) {
  const destination = path.join(root, file);
  if (process.argv.includes("--check")) {
    assert.equal(fs.readFileSync(destination, "utf8").replace(/\r\n/g, "\n"), expected, file + " is out of sync");
  } else {
    fs.writeFileSync(destination, expected);
  }
}
