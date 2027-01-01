# Next-Rules 3.1 · 未来分流

[![规则同步](https://github.com/JJorigin/next-rules/actions/workflows/sync-rules.yml/badge.svg?branch=main)](https://github.com/JJorigin/next-rules/actions/workflows/sync-rules.yml) [![兼容性验证](https://github.com/JJorigin/next-rules/actions/workflows/verify.yml/badge.svg?branch=main)](https://github.com/JJorigin/next-rules/actions/workflows/verify.yml)

Next-Rules 让常用国内网站直连，并为 AI、YouTube、Telegram 和流媒体等服务分别选择线路。节点由你自己的订阅提供。

**从旧版升级时请先更新主控模板或本地脚本。** 规则集地址和缓存目录已改变。等 52 份名单全部加载后再使用。[升级和批量部署](docs/UPGRADE.md)

## 安装

同一订阅只需选择一种方式。安装后，在客户端切换到 **规则模式**。

### 远程下发（共用 YAML）

以下链接只供主控导入模板。客户端请使用主控生成的完整订阅。

```text
https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/next-rules.yaml
```

#### 3X-UI 远程下发

1. 打开 **订阅设置 → Clash / Mihomo**，开启 **启用路由**。
2. 在 **全局路由规则** 中填入上面链接并保存。
3. 等面板下载完模板，再刷新客户端订阅。如果只看到原来的 `PROXY` 组，请稍后再刷新，确认能看到 **默认代理** 和 **AI服务** 等分组。

#### 妙妙屋 X 远程下发

1. 打开 **模板管理**，点击右上角的 **新建模板**。
2. 在 **创建模板** 窗口中，将 **模板类型** 选为 **Clash (.yaml)**，再点 **链接**。
3. 在 **模板链接** 中粘贴上面地址，**模板名称** 填 `Next-Rules.yaml`。点击 **预览内容** 核对版本，再点 **导入并创建**。
4. 回到模板列表，点击 `Next-Rules.yaml` 这一行的 **☆** 设为默认。星标变为 **★**，名称旁出现 **默认** 标签即设置成功。

**设为默认会影响所有使用默认 Clash 模板的套餐。** 若只想给某个订阅或套餐使用，或它已指定其他模板，可跳过第 4 步，在该订阅或套餐中直接选择 `Next-Rules.yaml`。

#### 客户端导入（两个主控通用）

在 **Clash Verge Rev** 或 **FlClash Windows** 中导入主控生成的完整 Mihomo 订阅。已导入的订阅直接刷新。展开 **默认代理**，确认能看到自己的节点。

### Clash Verge Rev 本地脚本

如果 3X-UI 或妙妙屋 X 已下发 Next-Rules，跳过这一步。

1. 导入你的节点订阅，右键该订阅并选择 **扩展脚本**。
2. 复制完整脚本，粘贴到编辑器并保存，再刷新订阅。 [打开脚本](https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/next-rules.js)

### 首次使用或换设备

1. 打开 **默认代理**，选一条可用线路。等所有规则集下载完成。
2. 确认规则集没有下载失败或条目为零的提示。在连接页面检查国内常用网站是否直连、常用 AI 网站是否命中 **AI服务**。
3. 若有规则集下载失败且没有缓存，请先暂停使用，换一条可用线路后更新规则集。缺少名单可能导致连接被拒绝、国内网站变慢或海外服务误走直连。批量部署请先做[安装前检查](docs/UPGRADE.md)。

## 怎么分流

局域网和已识别的国内网站通常直连。Kimi、通义、豆包和 DeepSeek 等国内服务优先直连。已确认的海外 AI 服务、部分国际版应用和广告有单独的规则。域名没有匹配时，已知的国内 IP 优先直连，再按服务地址或应用进程分流。剩余连接走默认代理。

| 策略组 | 处理的流量 |
| --- | --- |
| 🚀 **默认代理** | 其他规则未匹配的连接。 |
| 🤖 **AI服务** | ChatGPT（含语音）、Claude、Gemini、Grok、OpenRouter、Cursor、Copilot、Perplexity、Qoder、Lovart 等。 |
| 🔍 **谷歌服务** | Google 搜索、Gmail 和 Google 账号登录，包括 YouTube 调用的 Google 登录。 |
| 📺 **YouTube** | YouTube 页面、视频、缩略图和 YouTube Music。默认跟随谷歌服务组，也可以单独选线路。 |
| 🎬 **全球流媒体** | Netflix、Disney+、HBO Max、Prime Video、Apple TV+、Spotify、Twitch 等。 |
| 🌏 **亚太流媒体** | 香港的 myTV SUPER、Now TV、Viu，台湾的动画疯、LiTV、Hami Video，日本的 ABEMA、TVer，以及哔哩哔哩和爱奇艺的国际版等。 |
| 💬 **电报专用** | Telegram 应用、网页版、`t.me` 链接及已收录的 Telegram 地址。 |
| Ⓜ️ **微软服务** | Outlook、OneDrive、Microsoft 365 和 MSN 的部分服务。已识别的国内微软服务直连，Copilot 走 AI 组。 |
| 🍎 **苹果服务** | iCloud 等苹果服务。已识别的中国区苹果服务直连，Apple TV+ 走全球流媒体组。 |
| 💰 **币圈专用** | Binance、OKX、Bybit、Coinbase、Gate、BitMart、AiCoin、Solscan、dYdX 等。TradingView 沿用常规分流。 |
| 🖥️ **软件分流** | Steam、Discord、Epic Games、WhatsApp 的常用服务域名。其他连接可按应用进程识别，已匹配的国内连接仍直连。 |
| ♻️ **自动选择** | 按连通性和延迟从订阅中挑选代理节点。 |
| 🛑 **广告拦截** | 已收录的广告默认拦截。选 `DIRECT` 可放行并直连。 |

流媒体组内的平台共用该组当前选择的线路。观看地区限定内容时，在对应组选择该地区可用的节点。TikTok 沿用常规分流。 [查看完整流媒体清单](docs/MEDIA.md)

### 怎么选线路

在客户端的 **代理** 或 **代理组** 页面，展开对应组。选具体节点可固定线路，选 **自动选择** 由客户端挑选。场景组里的 **`DIRECT`** 表示手动直连。

**看不到节点时**，先检查主控的节点范围，再刷新完整订阅。妙妙屋 X 下发的组中可能有 `REJECT`（拒绝连接）。不要为恢复联网随意改成 `DIRECT`。

FlClash Windows 若要按应用分流，请开启 **查找进程**。

## Windows 的 TUN 和 DNS

开启 **TUN（虚拟网卡）** 后，请手动开启 **严格路由**。

- **Clash Verge Rev** 在 **设置 → 虚拟网卡模式** 旁点齿轮，开启 **自动设置全局路由** 和 **严格路由**。有 **DNS 模式** 选项时保持 **Auto**。
- **FlClash Windows** 在 **工具 → 进阶配置 → 网络 → 虚拟网卡 → 添加覆写项** 添加并开启 **严格路由**。

Next-Rules 不设置 DNS 服务器，解析由订阅和客户端决定。严格路由不能保证 DNS 不泄漏。规则匹配 IP 时不会额外查询 DNS。批量装机前，先在一台设备上确认 DNS 出口，并试用常访问的网站。

部分 STUN 请求会改走默认代理。网页通话仍可能暴露本地网络出口，使用前请单独检查 WebRTC。

## 如何更新

**日常更新不用重新导入 YAML 或粘贴 JS。** 项目每 6 小时检查上游，验证通过后发布名单。客户端运行时每 24 小时通过默认代理从 jsDelivr 检查更新。网络和缓存可能让新内容晚些生效。

国内直连、服务域名、网段和进程名单都从远端更新。VPSDance 或 MetaCubeX 其中一家收录的新 AI 域名，通过检查就能加入。共享云网段、跨组冲突和全新进程需要额外核对。更换下载地址、调整匹配顺序或增加策略组时，仍需升级主配置。

**升级主配置** 时，按安装方式操作。

- **3X-UI** 使用主线模板链接，确认主控已获取新模板，再刷新客户端订阅。
- **妙妙屋 X** 在 **模板管理** 检查正在使用的模板。若版本较旧，先在该行点击同步按钮更新模板，再刷新客户端订阅。
- **Clash Verge Rev 本地脚本** 重新复制最新脚本，替换后保存。

[发布版本](https://github.com/JJorigin/next-rules/releases) · [旧版归档](old/)

## 来源和反馈

国内外服务分类主要来自 MetaCubeX，AI 名单结合 VPSDance 和 MetaCubeX。Claude 服务入口、ChatGPT 语音和 Telegram 地址另查各自的官方清单。 [规则来源与许可](docs/NOTICE.md)

反馈时请附上客户端版本和命中的策略组，先隐藏订阅地址、节点信息和 IP。 [提交 Issue](https://github.com/JJorigin/next-rules/issues)

本项目仅用于网络技术研究、学习和配置交流。请遵守所在地法律法规及所用服务的条款，使用风险由使用者自行承担。

由 **JJorigin** 维护。
