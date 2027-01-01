
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const policy = require("./policy.cjs");
const media = require("../config/media-platforms.json");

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
  "ai-stop": "AI 域名核对表。没有命中 AI 组的已知海外 AI 请求会被拒绝。",
  "priority-guard": "优先分流的补充检查。指定名单缺失时，阻止已确认的海外服务误走直连。",
  "ai-check": "独立下载的第二份核对表。两表更新不同步时，任意一份命中都能阻止误分流。",
  "local-ip": "局域网等本地地址。",
  "local-host": "路由器等本地设备的域名。",
  "meta-stun": "用于识别部分通话和网页连接的 STUN 服务。",
  "stun-pattern": "按域名特征补充识别 STUN 服务。",
  "voice-port": "仅与语音地址和 UDP 一起使用。",
  "default-traffic": "其余 TCP 和 UDP 连接走默认代理。本表下载失败且无可用缓存时，未分类连接会被拒绝。",
  "meta-cn-priority": "优先直连的中国区服务。",
  "meta-telegram-service-ip": "由 MetaCubeX 维护的 Telegram 网段。",
  "meta-apac-priority": "优先识别与国内服务同品牌的国际版。",
  "extra-cn": "国内服务的域名补充条件。",
  "extra-ads": "广告域名补充条件。",
  "extra-google": "谷歌服务的域名补充条件。",
  "extra-microsoft": "微软服务的域名补充条件。",
  "extra-media-global": "全球流媒体的域名补充条件。",
  "extra-media-apac": "亚太流媒体补充条件。与亚太主表共同核对国际版服务。",
  "extra-ai-native": "补充已核实的海外 AI 服务，防止缺表时按国内 IP 直连。",
  "ai-context": "按应用进程和网络地址补充识别 AI 服务。已命中国内直连规则的连接会跳过这一步。",
  "ai-domain": "AI 网站和接口。首次使用请确认名单下载成功，避免遗漏分流。",
  "ai-regex": "在国内直连前核对 AI 专用主机和已确认的海外 AI 服务。",
  "claude-inbound": "Claude 官方入口。只匹配服务入口地址，优先于通用 Google 网段。",
  "ai-voice": "ChatGPT 语音。只匹配发往名单内地址、目标端口为 3478 的 UDP 请求。",
  crypto: "交易所与行情服务。",
  "crypto-priority": "少数同时列入国内分类的币圈服务优先走币圈组。",
  "crypto-late": "与币圈主表共同核对海外专用目标。普通行情接口仍在国内地址直连后识别。",
  software: "软件进程名单随远程规则更新。使用 FlClash Windows 时请开启「查找进程」。",
  "telegram-ip": "Telegram 官方公布并经 MetaCubeX 核对的服务地址。",
  "meta-cn": "国内网站和已识别的中国区服务直连。",
  "meta-cn-ip": "已知的国内地址优先直连。",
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
  const split = policy.providers["next-rules-" + id + "-domain"];
  const label = item.name.replace(/\s+/g, " ").trim();
  const subject = /[a-z0-9]$/i.test(label) ? label + " " : label;
  providerNotes[id] = subject + (split ? "的补充规则，可按应用进程识别。" : "的播放和服务域名。");
  if (split) providerNotes[id + "-domain"] = subject + "的域名，优先于进程匹配。";
}
const sections = {
  group: "策略组 · 在客户端选择线路。DIRECT 表示直连，REJECT 表示拒绝连接。",
  providers: "规则集 · 客户端通过默认代理从 jsDelivr 下载，每 24 小时检查一次。日常更新无需重新导入模板。首次使用请确认所有名单已下载。",
  routes: "分流顺序 · 从上往下匹配。先命中的规则决定出口，策略组在界面上的排列顺序不影响分流。"
};
const routeNotes = {
  "local-ip": "本地网络地址直连。",
  "meta-stun": "对部分国内 STUN 请求使用默认代理，减少 WebRTC 暴露本地出口的风险。",
  "local-host": "本地域名直连，广告请求交给广告拦截组。",
  "ai-domain": "先识别 AI 服务，再检查通用国内域名。",
  "ai-stop": "再核对已知海外 AI 服务。名单更新不同步时，阻止已识别的 AI 请求误走直连。",
  "meta-apac-priority": "优先识别亚太国际版，避免国内品牌分类抢先匹配。",
  "meta-cn-priority": "苹果、微软和 Steam 的中国区服务直连。",
  "crypto-priority": "先识别少量与国内分类重叠的交易所服务。",
  "meta-cn": "其余已识别的国内域名直连。",
  "meta-youtube": "先匹配 YouTube，再匹配谷歌服务。谷歌账号登录仍走谷歌服务组。",
  "media-linetv-domain": "先匹配亚太流媒体，再匹配全球流媒体。",
  "media-channel4": "全球流媒体包含 Apple TV+，先于苹果服务匹配。",
  "meta-apple": "其他苹果服务和 Telegram 各走自己的组。",
  "meta-ai": "同时属于微软和海外 AI 的服务优先走 AI 组。",
  "meta-cn-ip": "仅使用已知地址，不为匹配规则额外查询 DNS。国内地址先直连。",
  "claude-inbound": "已知的国内地址优先直连，再按 Claude 官方入口识别 AI 流量。",
  "voice-port": "语音必须同时符合 UDP、端口和官方地址三个条件。",
  "ai-context": "最后按补充名单和进程识别，避免抢先匹配国内服务。",
  "default-traffic": "其余连接使用默认代理。安全条件都未通过时，拒绝未匹配的请求。"
};
const providerNote = name => providerNotes[name.replace(/^next-rules-/, "")];
const noted = new Set();
const ruleNotes = policy.routes.map(([condition]) => {
  const keys = [].concat(condition).filter(x=>x.startsWith("RULE-SET,")).map(x=>x.split(",")[1].slice("next-rules-".length));
  const key = keys.includes("ai-stop") ? "ai-stop" : keys.includes("meta-stun") ? "meta-stun" : keys[0];
  if (keys.includes("stun-pattern") || noted.has(key)) return null;
  noted.add(key);
  return routeNotes[key];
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
const template = fs.readFileSync(path.join(__dirname, "runtime.js"), "utf8");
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
  "# 将本文件地址粘贴到「模板链接」，「模板名称」填 Next-Rules.yaml，先「预览内容」，确认后点击「导入并创建」。",
  "# 返回列表，点击模板行的 ☆ 设为默认，确认出现「默认」标签。仅供单个订阅使用时可单独指定模板。",
  "# 客户端请导入主控生成的完整订阅，无需再叠加 Next-Rules 本地脚本。",
  "# 首次使用前请确认所有规则集已下载。缺少名单可能出现误分流或连接被拒绝。",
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
  "平台的域名和地址随远程规则集更新，无需为名单变化重新导入模板。",
  ""
].join("\n");

for (const [file, expected] of [
  ["next-rules.yaml", yaml], ["next-rules.js", script], ["docs/MEDIA.md", mediaGuide]
]) {
  const destination = path.join(root, file);
  if (process.argv.includes("--check")) {
    assert.equal(fs.readFileSync(destination, "utf8").replace(/\r\n/g, "\n"), expected, file + " is out of sync");
  } else {
    fs.writeFileSync(destination, expected);
  }
}
