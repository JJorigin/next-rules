# 维护与验收

用户使用方法见仓库根目录 README。本文件供维护者检查生成、更新和测试过程。

## 生成与同步

需要 Node.js、Python 及 `tools/requirements-sync.txt` 中的依赖。

```sh
python -m pip install -r tools/requirements-sync.txt
python tools/sync-rules.py --fetch
node tools/build-v2.cjs
python tools/sync-rules.py
node tools/build-v2.cjs --check
node tools/check-v2.cjs
python test/check-yaml.py
python test/build-mmwx.py
```

`sync-rules.py` 完整保存上游 AI 原文。分流视图按匹配类型拆分，并排除公共 CDN、认证挑战、通用遥测、宽泛关键词和共享云网络。原始条目、使用的条目及排除记录可以逐一核对。流媒体补充来源也生成域名视图。来源摘要记录于 `rules/sources.json`。

主入口为根目录 `next-rules.yaml`、`next-rules.js` 与 `MEDIA.md`。`v2/` 入口及 `rules/next-rules.*` 是同内容的兼容入口，由同一生成器更新。历史发布入口按原始 Git 对象归档在 `old/`，摘要见 `old/manifest.json`。

HTTP 提供者输出远程引用、24 小时更新和代理下载设置。`v2/data/source-cache.json` 供生成独立规则文件及测试使用。流媒体和币圈的完整清单由同步任务验证后在本仓库提供。Telegram 使用 MRS 远程网段，并以客户端的 Telegram GeoIP 分类补充。ChatGPT 语音 IP 直接由官方 JSON 生成，纯地址匹配限定为 UDP 3478。已知 ChatGPT 域名继续由域名规则匹配，包括 TCP 连接。

首装没有有效缓存时，Mihomo 使用部分 HTTP 提供者的 `payload`。下载成功后整份替换为远端数据。AI 备用条目取自过滤后的 VPSDance 源，排除在发布测试中无远程数据也能被内核识别的条目。`v2/data/ai-native.json` 记录通过域名和目标地址交叉测试的条目。新增条目默认保留备用，移除的条目自动消失。禁止未经内核复核直接扩大豁免范围。数据库变更导致分类丢失时，先复核归属，必要时移出豁免清单后重建。备用规则超过校验上限时需复核新增内容。

流媒体备用域名必须存在于上游。Crunchyroll 用同来源生成的 YAML，避免 Concord 的文本备用条目计数正常却不匹配。地址列表不会写入主配置。备用规则无法覆盖未下载的语音地址、所有进程和后续新增服务。首次使用应检查更新时间与下载结果，不能只看条目总数。

## 妙妙屋 X 验收

`test/build-mmwx.py` 校验并编译[公开的 V3 实现](https://github.com/mmwx-group/mmwX-plugins/tree/e5cb8f5fd9226a1846b787e33e5dee31998e13e5/proxyparser)。模板兼容 RE2，远程选择组保留位于手动直连之前的 REJECT。V3 删除空自动组后优先拒绝连接。3X-UI 原始配置由内核按类型排除该选项。用户手动指定或客户端已经记住的 DIRECT 不会被强行修改。

新主控先用独立订阅测试正常节点、仅流量提示、空节点、恢复节点四种情况。主控拦截空订阅时，检查客户端有无保留旧配置。若主控返回空节点配置，请在无历史选择的客户端确认默认组和 AI 组都拒绝连接。记录实际主控版本及模板更新时间。模板从链接保存后，升级时需核对主控保存的内容。

升级本地脚本时，仍受原订阅引用的旧规则集会保留。更换来源的规则集使用新的缓存路径，避免 Mihomo 在刷新后仍读取旧条目。

同步任务每 6 小时检查一次。空文件、重复 YAML 键、不支持的类型、无效或非公开的语音地址、来源缺失、单个规则集超过 30% 的删减或异常增长，都会中止同步。所有输入校验完成后才生成文件。真实内核回归通过后才提交，失败时需要维护者检查工作流。

同步提交前运行 Mihomo 回归。FlClash 的两个内核在独立的完整验证流程中检查，避免发行包变化阻断名单更新。另设每日完整验证，使用当时的官方分类数据库复验，避免来源清单未改变时漏掉数据库更新带来的分类变化。定时任务的实际运行时间以 GitHub Actions 调度为准。

## DNS 出口

远程 YAML 只提供分流，客户端本地脚本保留传入的 DNS 设置及其引用的规则集、策略组。Mihomo 采用订阅或客户端提供的解析器。分流阶段仅用域名和连接已知的真实目标 IP，私网、国内和专用 IP 条件均不另行触发解析。

验收需分别验证分流与客户端 DNS。已发布 2.3 的 DNS 方案和对照数据见 [2.3 审计记录](AUDIT-2.3.md)。

## 业务匹配顺序

规则依次使用可见的域名、已有目标 IP 和进程等信息。只带有未收录域名的连接进入相应进程兜底或默认代理。

1. 已知私网地址、可能被国内分类直连的部分 STUN 请求、局域网域名、广告、AI 明确域名、常用海外品牌备用分类及需要优先识别的国际版服务。
2. 国内服务域名直连。
3. AI 正则域名、YouTube、Google、币圈、亚太和全球流媒体及其他服务分类。
4. 海外 AI 分类排除通用素材与客服平台后，使用已有目标 IP 匹配语音 UDP 端口与 Telegram、Netflix、Google 专用网段，再判断普通国内 IP 直连。
5. 主清单的补充条件、媒体来源剩余条件、软件进程兜底和默认代理。

Google 与 YouTube 共享基础设施。可识别 YouTube 域名时使用 YouTube 组；仅识别 Google 地址且没有更精确分类时，使用 Google 组。IP 兜底不等于能够从共享 IP 还原具体业务。

外部规则集的入口也带 `no-resolve`。即使上游增加 IP 条件，也只匹配已有地址。需要补充国内直连时，验证具体业务域名的来源、规则优先级和海外服务重叠后再添加。

代理目标不支持 UDP 时，Mihomo 会继续匹配下一条规则。因此每条专用代理规则后都有同条件 UDP 拒绝规则，避免落到其他出口。手动 DIRECT 保留在场景组中；默认代理、自动选择和空候选不会自动转为直连。

## 真实内核回归

在 Windows 下安装 Go 1.26 或更高版本、Node.js、Python 后运行：

```sh
python test/check-panel-source.py
go build -o .cache/panel-merge.exe ./test/panel-merge.go
python test/fetch-resources.py
node test/regression.cjs 1.19.33
node test/regression.cjs 1.19.34
node test/regression.cjs flclash
node test/ip-resolution.cjs 1.19.33
node test/ip-resolution.cjs 1.19.34
node test/ip-resolution.cjs flclash
node test/ip-resolution.cjs 1.19.33 --metadb
node test/ip-resolution.cjs 1.19.34 --metadb
node test/ip-resolution.cjs flclash --metadb
node test/ip-resolution.cjs 1.19.33 --ipv6
node test/ip-resolution.cjs 1.19.34 --ipv6
node test/ip-resolution.cjs flclash --ipv6
node test/ip-resolution.cjs 1.19.33 --metadb --ipv6
node test/ip-resolution.cjs 1.19.34 --metadb --ipv6
node test/ip-resolution.cjs flclash --metadb --ipv6
node test/http-update.cjs 1.19.33
node test/http-update.cjs 1.19.34
node test/regression.cjs 1.19.35
node test/ip-resolution.cjs 1.19.35
node test/http-update.cjs 1.19.35
node test/regression.cjs 1.19.35 --mmwx
node test/concord.cjs panel
node test/concord.cjs mmwx
node test/concord.cjs empty
node test/concord.cjs cold
```

测试资源来自官方发行资产，下载后核对 SHA-256。分类数据库使用测试当时的官方版本，精确摘要写入 `.cache/resources/manifest.json`；内核固定版本。3X-UI 的合并实现与 v3.12.0 官方源码逐段比较。测试读取实际生成的 YAML，并与 JS 输出比较。

全部节点与观察出口均为回环模拟，分流测试的 DIRECT 目标改为单独的模拟出口。测试进程关闭 TUN，不修改系统代理和用户配置。未知域名使用本地控制的 DNS 响应，已知 IP 配合域名嗅探分别验证。测试还使用改名后的独立 Node 程序，实际触发 Cursor、Steam 的进程条件。

YAML 与 3X-UI 合并测试核对远程规则不改写订阅的 DNS。脚本回归使用原来提供的回环 DNS 验证域名识别，覆盖备用解析器、自定义策略及其组名引用。专用语音规则测试包含 UDP 3478、其他 UDP 端口和普通 TCP 的对照。

覆盖节点名称、元数据过滤、手动 DIRECT 候选、节点提供者、空列表、两种入口、国内域名与 IP、IPv6 目标、专用服务、YouTube 跟随及独立选择、UDP 保护、首次下载失败和 HTTP 缓存更新。另对 GeoIP.dat、MMDB、客户端默认 MetaDB 验证已知 IP、仅有域名及 Fake-IP，并模拟上游规则集增加可触发解析的 IP 条件。结果写入 `.cache/*results*.json` 与 `.cache/ip-resolution-*.json`。

这些检查验证规则选择及内核处理，不等于验证每个网站的登录、地区解锁或播放。实际装机还需检查客户端的 TUN、严格路由、DNS 和公网出口。分流规则不会承诺全面阻止浏览器 WebRTC 暴露直连出口。

HTTP 返回错误和 YAML 解析失败时，内核保留旧缓存；格式正确但内容不完整的远程文件可能被内核接受。构建和同步校验会拦截已知异常，不能代替上游维护和故障监测。
