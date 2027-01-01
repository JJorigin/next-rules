# Next-Rules 维护与验收

用户安装步骤见[首页](../README.md)。根目录为主入口。生成器同时更新 `v2/` 与 `rules/next-rules.*` 兼容入口。旧版文件与摘要在 [old](../old/)，发布标签不随名单更新而移动。

## 名单如何更新

| 内容 | 更新方式与保护 |
| --- | --- |
| 国内、海外服务、广告、交易所、软件 | [MetaCubeX](https://github.com/MetaCubeX/meta-rules-dat) 的同一提交生成 17 份分类。软件只取四类应用的指定服务域名。国内地址优先于海外地址分类和进程兜底。 |
| AI | 保留 [VPSDance](https://github.com/VPSDance/ai-proxy-rules) 完整快照，实际匹配使用审核过的子集。已认可范围内的新域名或有 MetaCubeX 对应 AI 分类印证的新服务可自动进入名单。新进程、网络、正则和未获印证的独立域名保留待核对。 |
| ChatGPT 语音 | 校验 [OpenAI 官方地址](https://openai.com/chatgpt-voice.json)。专用 IP 规则仅限 UDP 3478。 |
| Telegram | [官方地址](https://core.telegram.org/resources/cidr.txt) 需在 MetaCubeX 的 Telegram 网段内。远程地址表之外，客户端自己的 GeoIP 仍参与匹配。 |
| 流媒体 | 以 MetaCubeX 为主，保留现有独立平台补充源。补充源仅在已认可的域名范围内扩展，不自动新增进程或地址条件。 |

上游撤销的条目会从相应视图移除。同一目标仍可能命中其他分类、客户端的 GeoSite / GeoIP 或主模板中的明确例外。原生分类由客户端管理，远程更新不会强制替换客户端数据库。应用进程、平台目录、策略组、少量冲突例外及离线备用名单随主模板升级。

每 6 小时检查一次。分来源比较摘要、增删比例、命名范围、敏感域名及地址重叠。异常分组保留已验证版本，其他更新独立进入整体验收。出现 `held` 时工作流最终报告失败并在下轮重试。`quarantined` 表示新增项未启用。若整体回归失败，不提交候选内容。

只读任务生成补丁。内容有变化时运行完整验证，检查测试前后的补丁摘要。独立写入任务仅接受可信主线提交上已有的生成文件，不允许新增、删除、重命名或修改工具和工作流。校验基线后正常快进推送。没有新名单时每 14 天重新验收一次并刷新[最近完整核验记录](../rules/verified.json)。

## 健康检查

每日检查 GitHub Raw 与主线文件，监测成功运行记录和客户端版本。jsDelivr 缓存滞后会显示提醒。上游新版本不自动替换已核验的可执行文件。自动化不会直接采纳其他仓库的代码。

[GitHub 定时任务](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) 可能延迟，并可能在公开仓库长期没有活动后停用。同平台的检查也可能一起停止。可把 `tools/health.py` 放在独立监控环境中每天运行，通过退出码判断异常。单独运行需要 Python 3.11 以上，无需写权限。持续异常、上游改格式或密钥权限变更时需要人工处理。

## 复现

Windows x64，Python 3.12、Node.js 24、Go 1.27、7-Zip。测试资源使用固定摘要，另验最新分类库。先在隔离副本中运行。

```powershell
python -m pip install --only-binary=:all: --require-hashes -r tools/requirements-sync.txt
python tools/sync-rules.py --fetch
node tools/build-v2.cjs
python test/verify.py
```

只复核已有快照时，跳过抓取与生成两行。测试结果在 `.cache/validation.json`，失败信息在 `.cache/failure.log`。测试核对 3X-UI 的合并函数、妙妙屋 X 公开模板处理器、Boa 脚本和实际 Windows 核心。只使用模拟订阅和本地回环，覆盖已知地址、仅有域名、Fake-IP、IPv6、无可用节点、冷启动、订阅更新、UDP 拒绝及新旧缓存迁移。

测试不修改系统代理或 TUN，无法替用户验证真实公网 DNS 出口、浏览器 WebRTC、服务登录、解锁和播放。上线前还需核对主线提交、自动验收、附件摘要和公开下载内容。
