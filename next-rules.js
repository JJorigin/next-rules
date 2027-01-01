// Next-Rules 3.1 · Clash Verge Rev 订阅扩展脚本
// 右键节点订阅，打开「扩展脚本」，粘贴完整脚本并保存。刷新订阅后使用「规则」模式。
// 3X-UI 和妙妙屋 X 共用 next-rules.yaml。若主控已下发 Next-Rules，请跳过本地脚本。
// 脚本会替换原订阅的分流规则。远程名单可自动更新，升级脚本需重新粘贴。
// 首次使用前请确认所有规则集已下载。缺少名单可能出现误分流或连接被拒绝。
// DNS、TUN 和 IPv6 沿用订阅与客户端设置。
// 由 JJorigin 维护 · https://github.com/JJorigin/next-rules

const POLICY = {
  "version": "3.1",
  // 策略组 · 在客户端选择线路。DIRECT 表示直连，REJECT 表示拒绝连接。
  "group": {
    // 按连通性和延迟自动选节点。测速间隔为 5 分钟，组闲置时可暂停测速。
    "auto": "♻️ 自动选择 [系统]",
    // 未匹配其他规则的连接走这里。下载远程规则集也使用这个组。
    "default": "🚀 默认代理 [自选]",
    // ChatGPT、Claude、Gemini、Cursor 等。需要固定出口时，手动选一个节点。
    "ai": "🤖 AI服务 [自选]",
    // Google 搜索、Gmail 和 Google 账号登录。YouTube 调用的 Google 登录页也走这个组。
    "google": "🔍 谷歌服务 [自选]",
    // 视频、缩略图和 YouTube Music 默认跟随谷歌服务，也可单独选节点。
    "youtube": "📺 YouTube [自选]",
    // Netflix、Disney+、HBO Max、Prime Video、Apple TV+、Spotify、Twitch 等共用所选线路。
    "media": "🎬 全球流媒体 [自选]",
    // 香港的 Viu、台湾的动画疯、日本的 ABEMA 等共用所选线路。观看地区限定内容时，请选当地节点。
    "mediaAsia": "🌏 亚太流媒体 [自选]",
    // Telegram 客户端、网页版、t.me 链接和已收录的服务地址。
    "telegram": "💬 电报专用 [自选]",
    // Microsoft 365、Outlook、OneDrive 等。已识别的国内服务直连，Copilot 等走 AI 组。
    "microsoft": "Ⓜ️ 微软服务 [自选]",
    // iCloud 等苹果服务。已识别的中国区服务直连，Apple TV+ 走全球流媒体组。
    "apple": "🍎 苹果服务 [自选]",
    // 已收录的交易所和行情服务，如 Binance、OKX、Bybit、Coinbase、Gate 和 AiCoin。
    "crypto": "💰 币圈专用 [自选]",
    // 按常用域名和进程识别 Steam、Discord、Epic Games 和 WhatsApp。已按网站或地址分流的连接不受影响。
    "software": "🖥️ 软件分流 [自选]",
    // 默认用 REJECT 拦截广告。选 DIRECT 会放行并直连已收录的广告请求。
    "ads": "🛑 广告拦截 [系统]"
  },
  // 规则集 · 客户端通过默认代理从 jsDelivr 下载，每 24 小时检查一次。日常更新无需重新导入模板。首次使用请确认所有名单已下载。
  "providers": {
    // 按应用进程和网络地址补充识别 AI 服务。已命中国内直连规则的连接会跳过这一步。
    "next-rules-ai-context": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/context.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // AI 网站和接口。首次使用请确认名单下载成功，避免遗漏分流。
    "next-rules-ai-domain": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/domains-exact.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 在国内直连前核对 AI 专用主机和已确认的海外 AI 服务。
    "next-rules-ai-regex": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/domains-regex.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Claude 官方入口。只匹配服务入口地址，优先于通用 Google 网段。
    "next-rules-claude-inbound": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/claude-inbound.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // ChatGPT 语音。只匹配发往名单内地址、目标端口为 3478 的 UDP 请求。
    "next-rules-ai-voice": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/ai/voice-ip.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 交易所与行情服务。
    "next-rules-crypto": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/crypto/exchanges.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Channel 4 的播放和服务域名。
    "next-rules-media-channel4": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/channel4.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // ITVX / ITV 的播放和服务域名。
    "next-rules-media-itv": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/itv.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Fubo 的播放和服务域名。
    "next-rules-media-fubo": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/fubo.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Crunchyroll 的播放和服务域名。
    "next-rules-media-crunchyroll": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/crunchyroll.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // LINE TV 的补充规则，可按应用进程识别。
    "next-rules-media-linetv": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/linetv.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // LINE TV 的域名，优先于进程匹配。
    "next-rules-media-linetv-domain": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/linetv-domain.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // friDay 影音的播放和服务域名。
    "next-rules-media-friday": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/friday.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Hulu 日本站的播放和服务域名。
    "next-rules-media-hulujp": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/media/hulujp.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 软件进程名单随远程规则更新。使用 FlClash Windows 时请开启「查找进程」。
    "next-rules-software": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/software.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 少数同时列入国内分类的币圈服务优先走币圈组。
    "next-rules-crypto-priority": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/crypto-priority.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 与币圈主表共同核对海外专用目标。普通行情接口仍在国内地址直连后识别。
    "next-rules-crypto-late": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/crypto-late.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 局域网等本地地址。
    "next-rules-local-ip": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/local-ip.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 路由器等本地设备的域名。
    "next-rules-local-host": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/local-host.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 按域名特征补充识别 STUN 服务。
    "next-rules-stun-pattern": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/stun-pattern.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 仅与语音地址和 UDP 一起使用。
    "next-rules-voice-port": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/voice-port.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 国内服务的域名补充条件。
    "next-rules-extra-cn": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-cn.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 广告域名补充条件。
    "next-rules-extra-ads": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-ads.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 谷歌服务的域名补充条件。
    "next-rules-extra-google": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-google.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 微软服务的域名补充条件。
    "next-rules-extra-microsoft": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-microsoft.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 全球流媒体的域名补充条件。
    "next-rules-extra-media-global": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-media-global.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 亚太流媒体补充条件。与亚太主表共同核对国际版服务。
    "next-rules-extra-media-apac": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-media-apac.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 补充已核实的海外 AI 服务，防止缺表时按国内 IP 直连。
    "next-rules-extra-ai-native": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/extra-ai-native.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // AI 域名核对表。没有命中 AI 组的已知海外 AI 请求会被拒绝。
    "next-rules-ai-stop": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/ai-stop.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 独立下载的第二份核对表。两表更新不同步时，任意一份命中都能阻止误分流。
    "next-rules-ai-check": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/ai-check.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 其余 TCP 和 UDP 连接走默认代理。本表下载失败且无可用缓存时，未分类连接会被拒绝。
    "next-rules-default-traffic": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/default-traffic.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 国内网站和已识别的中国区服务直连。
    "next-rules-meta-cn": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/cn.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 广告域名。是否拦截由广告拦截组决定。
    "next-rules-meta-ads": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/ads.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 视频和缩略图。优先于通用 Google 域名。
    "next-rules-meta-youtube": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/youtube.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Google 搜索、登录和其他服务。
    "next-rules-meta-google": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/google.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 微软服务。AI 服务和已识别的中国区服务优先。
    "next-rules-meta-microsoft": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/microsoft.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 苹果服务。Apple TV+ 在流媒体组中单独识别。
    "next-rules-meta-apple": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/apple.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Telegram 网站、短链接和服务域名。
    "next-rules-meta-telegram": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/telegram.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 全球流媒体服务域名，包含 Apple TV+。
    "next-rules-meta-media-global": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/media-global.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 亚太流媒体服务域名，同组内共用线路。
    "next-rules-meta-media-apac": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/media-apac.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Steam、Discord、Epic Games 和 WhatsApp 的常用服务域名。
    "next-rules-meta-software": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/software.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 其他海外 AI 服务。已匹配的国内服务仍直连。
    "next-rules-meta-ai": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/ai.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 补充识别常用海外 AI 产品和接口。
    "next-rules-meta-ai-native": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/ai-native.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 已知的国内地址优先直连。
    "next-rules-meta-cn-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/cn-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 无法按域名识别时，补充匹配 Google 地址。
    "next-rules-meta-google-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/google-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 无法按域名识别时，补充匹配 Netflix 地址。
    "next-rules-meta-netflix-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/netflix-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Telegram 官方公布并经 MetaCubeX 核对的服务地址。
    "next-rules-telegram-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/telegram-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 优先识别与国内服务同品牌的国际版。
    "next-rules-meta-apac-priority": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/apac-priority.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 优先直连的中国区服务。
    "next-rules-meta-cn-priority": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/cn-priority.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 用于识别部分通话和网页连接的 STUN 服务。
    "next-rules-meta-stun": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/stun.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 由 MetaCubeX 维护的 Telegram 网段。
    "next-rules-meta-telegram-service-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/meta/telegram-service-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 优先分流的补充检查。指定名单缺失时，阻止已确认的海外服务误走直连。
    "next-rules-priority-guard": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/rules/sets/policy/priority-guard.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    }
  },
  // 分流顺序 · 从上往下匹配。先命中的规则决定出口，策略组在界面上的排列顺序不影响分流。
  // 每条规则依次写匹配条件和处理方式。末尾有 true 时，若节点不支持 UDP，就拒绝该 UDP 请求，避免改走其他线路。
  "routes": [
    // 本地网络地址直连。
    [
      "RULE-SET,next-rules-local-ip,no-resolve",
      "DIRECT"
    ],
    // 对部分国内 STUN 请求使用默认代理，减少 WebRTC 暴露本地出口的风险。
    [
      [
        "NETWORK,UDP",
        "RULE-SET,next-rules-meta-cn,no-resolve",
        "RULE-SET,next-rules-meta-stun,no-resolve"
      ],
      "🚀 默认代理 [自选]",
      true
    ],
    [
      [
        "NETWORK,UDP",
        "RULE-SET,next-rules-meta-cn,no-resolve",
        "RULE-SET,next-rules-stun-pattern,no-resolve"
      ],
      "🚀 默认代理 [自选]",
      true
    ],
    [
      [
        "NETWORK,UDP",
        "RULE-SET,next-rules-extra-cn,no-resolve",
        "RULE-SET,next-rules-meta-stun,no-resolve"
      ],
      "🚀 默认代理 [自选]",
      true
    ],
    [
      [
        "NETWORK,UDP",
        "RULE-SET,next-rules-extra-cn,no-resolve",
        "RULE-SET,next-rules-stun-pattern,no-resolve"
      ],
      "🚀 默认代理 [自选]",
      true
    ],
    // 本地域名直连，广告请求交给广告拦截组。
    [
      "RULE-SET,next-rules-local-host,no-resolve",
      "DIRECT"
    ],
    [
      "RULE-SET,next-rules-meta-ads,no-resolve",
      "🛑 广告拦截 [系统]"
    ],
    [
      "RULE-SET,next-rules-extra-ads,no-resolve",
      "🛑 广告拦截 [系统]"
    ],
    // 先识别 AI 服务，再检查通用国内域名。
    [
      "RULE-SET,next-rules-ai-domain,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-ai-native,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    // 再核对已知海外 AI 服务。名单更新不同步时，阻止已识别的 AI 请求误走直连。
    [
      [
        "RULE-SET,next-rules-meta-ai,no-resolve",
        "RULE-SET,next-rules-ai-stop,no-resolve"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    // 同时属于微软和海外 AI 的服务优先走 AI 组。
    [
      [
        "RULE-SET,next-rules-meta-ai,no-resolve",
        "RULE-SET,next-rules-ai-check,no-resolve"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-ai-stop,no-resolve",
      "REJECT"
    ],
    [
      "RULE-SET,next-rules-ai-check,no-resolve",
      "REJECT"
    ],
    // 优先识别亚太国际版，避免国内品牌分类抢先匹配。
    [
      "RULE-SET,next-rules-meta-apac-priority,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    // 苹果、微软和 Steam 的中国区服务直连。
    [
      "RULE-SET,next-rules-meta-cn-priority,no-resolve",
      "DIRECT"
    ],
    // 先识别少量与国内分类重叠的交易所服务。
    [
      "RULE-SET,next-rules-crypto-priority,no-resolve",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-priority-guard,no-resolve",
      "REJECT"
    ],
    [
      "RULE-SET,next-rules-extra-ai-native,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-extra-media-apac,no-resolve",
        "RULE-SET,next-rules-meta-media-apac,no-resolve"
      ],
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-crypto-late,no-resolve",
        "RULE-SET,next-rules-crypto,no-resolve"
      ],
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-ai-regex,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    // 其余已识别的国内域名直连。
    [
      "RULE-SET,next-rules-meta-cn,no-resolve",
      "DIRECT"
    ],
    [
      "RULE-SET,next-rules-extra-cn,no-resolve",
      "DIRECT"
    ],
    // 先匹配 YouTube，再匹配谷歌服务。谷歌账号登录仍走谷歌服务组。
    [
      "RULE-SET,next-rules-meta-youtube,no-resolve",
      "📺 YouTube [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-google,no-resolve",
      "🔍 谷歌服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-extra-google,no-resolve",
      "🔍 谷歌服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-crypto,no-resolve",
      "💰 币圈专用 [自选]",
      true
    ],
    // 先匹配亚太流媒体，再匹配全球流媒体。
    [
      "RULE-SET,next-rules-media-linetv-domain,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-media-friday,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-media-hulujp,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-media-apac,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-extra-media-apac,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    // 全球流媒体包含 Apple TV+，先于苹果服务匹配。
    [
      "RULE-SET,next-rules-media-channel4,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-media-itv,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-media-fubo,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-media-crunchyroll,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-media-global,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-extra-media-global,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    // 其他苹果服务和 Telegram 各走自己的组。
    [
      "RULE-SET,next-rules-meta-apple,no-resolve",
      "🍎 苹果服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-telegram,no-resolve",
      "💬 电报专用 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-meta-ai,no-resolve",
        "RULE-SET,next-rules-meta-microsoft,no-resolve"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-microsoft,no-resolve",
      "Ⓜ️ 微软服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-extra-microsoft,no-resolve",
      "Ⓜ️ 微软服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-ai,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    // 仅使用已知地址，不为匹配规则额外查询 DNS。国内地址先直连。
    [
      "RULE-SET,next-rules-meta-cn-ip,no-resolve",
      "DIRECT"
    ],
    // 语音必须同时符合 UDP、端口和官方地址三个条件。
    [
      [
        "NETWORK,UDP",
        "RULE-SET,next-rules-voice-port,no-resolve",
        "RULE-SET,next-rules-ai-voice,no-resolve"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-telegram-ip,no-resolve",
      "💬 电报专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-telegram-service-ip,no-resolve",
      "💬 电报专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-netflix-ip,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    // 已知的国内地址优先直连，再按 Claude 官方入口识别 AI 流量。
    [
      "RULE-SET,next-rules-claude-inbound,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-google-ip,no-resolve",
      "🔍 谷歌服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-crypto-late,no-resolve",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-meta-software,no-resolve",
      "🖥️ 软件分流 [自选]",
      true
    ],
    // 最后按补充名单和进程识别，避免抢先匹配国内服务。
    [
      "RULE-SET,next-rules-ai-context,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-media-linetv,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-software,no-resolve",
      "🖥️ 软件分流 [自选]",
      true
    ],
    // 其余连接使用默认代理。安全条件都未通过时，拒绝未匹配的请求。
    [
      "RULE-SET,next-rules-default-traffic,no-resolve",
      "🚀 默认代理 [自选]",
      true
    ],
    [
      "MATCH",
      "REJECT"
    ]
  ]
};
const OWNED_GROUPS = new Set(Object.values(POLICY.group));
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
  if (!existing || Object.hasOwn(existing, "payload")) return false;
  // 原有同名规则集由下方注册表处理，保留订阅中被引用的定义。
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

function referencedProviders(config) {
  const used = new Set(), visited = new WeakSet();
  function read(text) {
    const rule = /\bRULE-SET\s*,\s*([^,\s)]+)/gi;
    const policy = /\brule-set:\s*([^#;]+)/gi;
    let match;
    while ((match = rule.exec(text))) used.add(match[1].toLowerCase());
    while ((match = policy.exec(text))) {
      for (const name of match[1].split(",")) used.add(name.trim().toLowerCase());
    }
  }
  const inspect = value => {
    if (typeof value === "string") {
      read(value);
      if (value.includes("%")) {
        try { read(decodeURIComponent(value)); } catch (_) { /* 原文已检查。 */ }
      }
    } else if (value && typeof value === "object" && !visited.has(value)) {
      visited.add(value);
      for (const [key, child] of Object.entries(value)) { inspect(key); inspect(child); }
    }
  };
  for (const [key, value] of Object.entries(config)) {
    if (!["rules", "proxy-groups"].includes(key)) inspect(value);
  }
  return used;
}

function ruleProviderRegistry(config, groupNames, used = new Set()) {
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
      // 不把订阅里尚未绑定的 DNS 或子规则名称悄悄指向本项目。
      if (!occupied && used.has(name)) continue;
      if (occupied && (occupied !== name || !sameProvider(providers[occupied], desired))) continue;
      // 若 DNS 或子规则依赖原有的下载代理或备用内容，保留原定义，另建分流规则集。
      if (occupied && used.has(name) && (providers[occupied].proxy !== desired.proxy ||
          Object.prototype.hasOwnProperty.call(providers[occupied], "payload"))) continue;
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
    const provider = definition;
    const directory = "./providers/next-rules/";
    return { ...provider, proxy: groupNames.get(provider.proxy) || provider.proxy, path: directory + name.slice("next-rules-".length) + (provider.format === "text" ? ".txt" : ".yaml") };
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
  return "AND,(" + conditions.map(condition => {
    const invert = condition.startsWith("NOT,");
    const row = ruleTokens(invert ? condition.slice(4) : condition, providerNames).join(",");
    return invert ? "(NOT,((" + row + ")))" : "(" + row + ")";
  }).join(",") + ")";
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
  const used = referencedProviders(config);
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
  const registry = ruleProviderRegistry(config, groupNames, used);
  for (const [name, definition] of Object.entries(POLICY.providers)) registry.add(name, definition);

  config["proxy-groups"] = [...buildGroups(groupNames, inlineNodes, providerNames), ...retained];
  config["rule-providers"] = registry.providers;
  config.rules = renderRules(registry.names, groupNames);
  return config;
}
