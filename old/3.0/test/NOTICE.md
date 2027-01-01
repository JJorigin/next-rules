# 测试来源

`panel-merge.go` 的合并及校验函数摘自 [3X-UI v3.13.0](https://github.com/MHSanaei/3x-ui/blob/v3.13.0/internal/sub/clash_service.go)，使用[原项目许可](../rules/licenses/3x-ui-LICENSE.txt)。测试主程序只提供回环模拟订阅，验证两种 DNS 选项下的合并结果。`check-panel-source.py` 会核对摘录与官方固定版本的源码一致。

`fixtures` 的外部规则数据与原作者许可见 [来源说明](../rules/NOTICE.md)。所有模拟节点使用回环地址。测试中用于分类的其他 IP 仅来自公开服务商或标准文档，不是用户 IP，测试不会连接这些地址。

[妙妙屋 X 公开插件](https://github.com/mmwx-group/mmwX-plugins/tree/bce3bfa34fff0bed7e7dee63b9302ee73dd5e9ac/proxyparser) 只在测试时按固定提交和归档摘要下载并编译。Windows 内核与分类库的下载地址及摘要在 [resources-lock.json](resources-lock.json)。Netflix IPv6 样本来自该清单所列的 MetaCubeX 分类文件。脚本测试使用 [Boa 0.22](https://github.com/boa-dev/boa/releases/tag/v0.22)。
