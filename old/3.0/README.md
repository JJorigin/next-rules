# Next-Rules 3.0 · 未来分流

[![规则同步](https://github.com/JJorigin/next-rules/actions/workflows/sync-rules.yml/badge.svg?branch=main)](https://github.com/JJorigin/next-rules/actions/workflows/sync-rules.yml) [![兼容性验证](https://github.com/JJorigin/next-rules/actions/workflows/verify-v2.yml/badge.svg?branch=main)](https://github.com/JJorigin/next-rules/actions/workflows/verify-v2.yml)

Next-Rules 让常用国内网站直连，并为 AI、YouTube、Telegram 和流媒体等服务分别选择线路。节点由你自己的订阅提供。

**3X-UI 和妙妙屋 X 均支持远程下发，共用同一份 `next-rules.yaml`。** 已有节点订阅的用户也可以在 Clash Verge Rev 中使用本地脚本。

## 安装

同一订阅只需选择一种方式。安装后，在客户端切换到 **规则模式**。

### 远程下发（共用 YAML）

以下链接供主控导入规则。客户端请使用主控生成的完整订阅地址。

**GitHub Raw**

```text
https://raw.githubusercontent.com/JJorigin/next-rules/main/next-rules.yaml
```

**jsDelivr 备用地址**（缓存可能晚于 GitHub）

```text
https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/next-rules.yaml
```

#### 3X-UI 远程下发

1. 打开 **订阅设置 → Clash / Mihomo**，开启 **启用路由**。
2. 在 **全局路由规则** 中填入上面任一链接并保存。

#### 妙妙屋 X 远程下发

1. 打开 **模板管理**，点击右上角的 **新建模板**。
2. 在 **创建模板** 窗口中，将 **模板类型** 选为 **Clash (.yaml)**，再点 **链接**。
3. 在 **模板链接** 中粘贴上面的 GitHub Raw 地址，**模板名称** 填 `Next-Rules.yaml`。点击 **预览内容** 核对版本，再点 **导入并创建**。
4. 回到模板列表，点击 `Next-Rules.yaml` 这一行的 **☆** 设为默认。星标变为 **★**，名称旁出现 **默认** 标签即设置成功。

**设为默认会影响所有使用默认 Clash 模板的套餐。** 若只想给某个订阅或套餐使用，或它已指定其他模板，可跳过第 4 步，在该订阅或套餐中直接选择 `Next-Rules.yaml`。

#### 客户端导入（两个主控通用）

在 **Clash Verge Rev** 或 **FlClash Windows** 中导入主控生成的完整 Mihomo 订阅。已导入的订阅直接刷新。展开 **默认代理**，确认能看到自己的节点。

### Clash Verge Rev 本地脚本

如果 3X-UI 或妙妙屋 X 已下发 Next-Rules，跳过这一步。

1. 导入你的节点订阅，右键该订阅并选择 **扩展脚本**。
2. 复制完整脚本，粘贴到编辑器并保存，再刷新订阅。 [打开脚本](https://raw.githubusercontent.com/JJorigin/next-rules/main/next-rules.js)

## 怎么分流

局域网和已收录的国内网站通常直连。已识别的海外服务走对应组。若域名没有匹配，已知的国内 IP 直连。只有域名又无法归类时，走默认代理。

| 策略组 | 处理的流量 |
| --- | --- |
| 🚀 **默认代理** | 其他规则未匹配的连接。 |
| 🤖 **AI服务** | ChatGPT（含语音）、Claude、Gemini、Grok、OpenRouter、Cursor、Microsoft Copilot、GitHub Copilot、Perplexity 等。 |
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

流媒体组内的平台共用该组当前选择的线路。观看地区限定内容时，在对应组选择该地区可用的节点。TikTok 沿用常规分流。 [查看完整流媒体清单](MEDIA.md)

### 怎么选线路

在客户端的 **代理** 或 **代理组** 页面，展开对应组。选具体节点可固定线路，选 **自动选择** 由客户端挑选。场景组里的 **`DIRECT`** 表示手动直连。

**看不到节点时**，先检查主控的节点范围，再刷新完整订阅。妙妙屋 X 下发的组中可能有 `REJECT`（拒绝连接）。不要为恢复联网随意改成 `DIRECT`。

FlClash Windows 若要按应用分流，请开启 **查找进程**。

## Windows 的 TUN 和 DNS

开启 **TUN（虚拟网卡）** 后，请手动开启 **严格路由**。

- **Clash Verge Rev** 在 **设置 → 虚拟网卡模式** 旁点齿轮，开启 **自动设置全局路由** 和 **严格路由**。有 **DNS 模式** 选项时保持 **Auto**。
- **FlClash Windows** 在 **工具 → 进阶配置 → 网络 → 虚拟网卡 → 添加覆写项** 添加并开启 **严格路由**。

DNS 由订阅或客户端设置决定。规则匹配 IP 时不会额外查询 DNS。批量装机前，先在一台设备上确认 DNS 出口，并试用常访问的网站。

### Edge 的 WebRTC 隐私选项

部分会被分到国内直连的 STUN 请求会改走默认代理。网页通话仍可能暴露本地网络出口。需要限制时，可按[微软的策略说明](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-browser-policies/webrtciphandlingurl)将 WebRtcIPHandlingUrl 的网址设为 `*`，处理方式选 `disable_non_proxied_udp`。部分网页通话可能受影响。

## 如何更新

**日常无需重装。** 项目每 6 小时检查上游名单，通过验证后更新。客户端运行时每 24 小时检查一次。首次使用时，请确认默认代理可用，远程名单已下载成功。下载失败时优先使用缓存，首次离线只能识别部分服务。

**升级主配置** 时，按安装方式操作。

- **3X-UI** 使用上面的主线链接，刷新客户端订阅并核对版本。
- **妙妙屋 X** 在 **模板管理** 检查正在使用的模板。若版本较旧，先在该行点击同步按钮更新模板，再刷新客户端订阅。
- **Clash Verge Rev 本地脚本** 重新复制最新脚本，替换后保存。

[发布版本](https://github.com/JJorigin/next-rules/releases) · [旧版归档](old/)

## 来源和反馈

国内外服务分类主要来自 MetaCubeX。AI 名单结合 VPSDance 和 MetaCubeX，ChatGPT 语音及 Telegram 地址采用官方清单。 [规则来源与许可](rules/NOTICE.md)

反馈时请附上客户端版本和命中的策略组，先隐藏订阅地址、节点信息和 IP。 [提交 Issue](https://github.com/JJorigin/next-rules/issues)

本项目仅用于网络技术研究、学习和配置交流。请遵守所在地法律法规及所用服务的条款，使用风险由使用者自行承担。

由 **JJorigin** 维护。
