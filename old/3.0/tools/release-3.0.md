## Next-Rules 3.0

- 每 6 小时检查上游，更新前自动验证。异常来源保留上次可用名单，客户端每 24 小时检查远程规则。
- 国内、交易所、软件和海外服务主要跟随 MetaCubeX。AI 继续结合 VPSDance，ChatGPT 语音和 Telegram 使用官方地址清单。
- 保留 2.7 的 DNS、TUN 和 IPv6 处理。按 IP 分流时不额外查询 DNS。已知国内地址优先于海外地址分类与应用进程。
- 修复部分旧缓存复用和首装缺少远程数据时的分流问题。旧版入口保留在 [old](https://github.com/JJorigin/next-rules/tree/main/old)。

## 升级

3X-UI 与妙妙屋 X 共用 YAML。更新主控模板后刷新完整订阅。Clash Verge Rev 本地使用者请替换扩展脚本。两种方式任选一种。

首次使用请确认能看到节点、远程规则集已成功下载。离线备用名单只能识别部分服务。主模板升级和客户端内核升级各自独立。

[安装步骤与策略组](https://github.com/JJorigin/next-rules#readme) · [流媒体清单](https://github.com/JJorigin/next-rules/blob/main/MEDIA.md) · [更新机制与边界](https://github.com/JJorigin/next-rules/blob/main/tools/MAINTAINING.md)
