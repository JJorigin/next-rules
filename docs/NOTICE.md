# 规则数据来源

本目录保留各上游来源的许可和署名。转换脚本、来源摘要和测试样本均随仓库公开。AI 分流视图从原始名单按匹配类型和服务归属生成。

| 数据 | 来源 | 许可 / 说明 |
| --- | --- | --- |
| AI 完整来源与域名视图 | [VPSDance/ai-proxy-rules](https://github.com/VPSDance/ai-proxy-rules) | [MIT](licenses/ai-proxy-rules-LICENSE.txt)，保留原作者版权声明 |
| 部分流媒体完整来源与域名视图 | [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) | [GPL-2.0](licenses/ios_rule_script-LICENSE.txt)，完整来源存于 [原始名单](../data/sources/media/) |
| Crunchyroll 域名数据 | [liandu2024/clash](https://github.com/liandu2024/clash/blob/main/list/Crunchyroll.list) | 保留来源；上游未单列许可 |
| 国内域名与地址、服务分类、广告、币圈及软件 | [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) | [GPL-3.0](licenses/MetaCubeX-LICENSE.txt)。按分类合并、筛选、转换后保存为 [文本规则](../rules/sets/meta/)，由 [转换脚本](../tools/meta_sync.py) 生成。另有少量项目补充条件 |
| Telegram 地址 | [Telegram 官方清单](https://core.telegram.org/resources/cidr.txt) | 同步前核对 MetaCubeX 的 Telegram 分类，合并相邻网段 |
| 软件进程、币圈优先及补充条件 | [项目审核文件](../config/routing-exceptions.json) | [单独分发](../rules/sets/policy/)，不自动导入第三方通配符 |
| 公共后缀与共享托管边界 | [Public Suffix List](https://publicsuffix.org/list/) | [MPL 2.0](https://mozilla.org/MPL/2.0/)。[转换后的数据](../data/meta/suffixes.json)由[解析器](../tools/boundaries.py)生成，保留公开后缀、通配符和私有后缀，校验时保守忽略例外。仅用于同步检查 |
| Claude 入口地址 | [Anthropic 官方说明](https://platform.claude.com/docs/en/api/ip-addresses#inbound-ip-addresses) | 只读取访问 Claude 服务的入口网段，不取从 Claude 发出的请求地址 |
| ChatGPT 语音地址 | [OpenAI 公开地址清单](https://openai.com/chatgpt-voice.json) | 同步时校验并转换为远程 IP 规则集 |

详细来源见 [服务清单与摘要](../data/sources/index.json) 和 [MetaCubeX 分类清单与摘要](../data/meta/manifest.json)。仓库中的上游快照用于同步校验和离线验收。

[分发清单](../rules/manifest.json)列出所有客户端规则的原文件、格式、条数、大小和 SHA-256。分发文件与对应的生成文件内容一致，沿用上表各自的来源与许可。LINE TV 与 friDay 先移除共享域名，再生成客户端名单。旧目录只供归档。
