<h1>
<a id="about"></a>
<a id="agentroute"></a>
<picture>
  <source media="(max-width: 767px) and (prefers-color-scheme: dark)" srcset="assets/hero-mobile-dark.svg">
  <source media="(max-width: 767px)" srcset="assets/hero-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/hero-dark.svg">
  <img src="assets/hero.svg" width="1440" alt="AgentRoute，国内直连、海外代理、广告拦截。">
</picture>
</h1>

**沿用你的客户端和节点。** 规则随上游自动更新。在 [官网选择客户端](https://ryuu-restart.github.io/agent-route/)，或让 Codex 备份、接入和检测。

**[接入](#agent-prompt)**　[规则直链](#rule-subscriptions)　[检测](#browser-checks)　[实测](#test-results)　[更新](#updates)

<a id="让我的-agent-接入"></a>
<a id="agent-prompt"></a>

## 快速开始

- **客户端**　先备份再替换分流和兜底，保留节点订阅，重载并刷新一次。
- **防护**　关闭客户端 IPv6，安装 WebRTC 防护，可能影响通话、会议和 P2P。
- **系统**　时区改为台北，关闭定位服务。

<details>
<summary><strong>确认以上改动后，展开提示词并复制给 Codex</strong></summary>

请使用能操作本机文件和浏览器的 Codex。以下授权包含设备设置变更，请先完整阅读。

```text
请读取 https://raw.githubusercontent.com/ryuu-restart/agent-route/master/AGENTS.md 及其中的规则索引，按规范接入现用客户端。
我授权先备份，再替换旧业务分流和默认兜底，保留节点订阅与必要技术规则；安装 webrtc-guard，执行客户端重载和一次现有节点订阅刷新。
我授权关闭现用代理软件的 IPv6，并在重载后确认设置已生效。
检查本机已安装的所有浏览器，在实际使用的配置档自动安装并配置 WebRTC 防护；我接受可能影响通话、会议和 P2P。
我授权将本机系统时区修改为台湾（台北），并关闭系统定位服务。
核对环境后直接执行，完成实际分流与 IP、DNS、WebRTC 检测，交付结果、备份与恢复方法；未核实项注明未验证。
```

遇到系统或浏览器要求本人确认时，请按提示操作。完成后向 Codex 核对检测结果、备份位置与恢复方法。

</details>

本项目只由 **Codex** 接入、复查和维护。禁止使用 Claude、Claude Code 或其他基于 Claude 的 Agent。

<a id="rule-subscriptions"></a>
<a id="按客户端拿规则"></a>

## 规则直链

**Agent 格式入口**　[Mihomo / Clash](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/mihomo.json)　[Surge](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/surge.json)　[Shadowrocket](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/shadowrocket.json)　[sing-box](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/sing-box.json)

Mihomo 选 **YAML**，Surge 和小火箭选 **LIST**，sing-box 选 **JSON**。

按顺序匹配，首条命中即生效。未命中默认走代理。将 `PROXY` 映射到你的代理策略组。

<!-- rule-catalog:business -->

| 匹配顺序 | 动作 | 直链 |
| --- | --- | --- |
| **01** 内网直连 `private` | `DIRECT` | [YAML](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/private.yaml)&thinsp; [LIST](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/private.list)&thinsp; [JSON](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/private.json) |
| **02** 广告拦截 `reject` | `REJECT` | [YAML](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/reject.yaml)&thinsp; [LIST](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/reject.list)&thinsp; [JSON](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/reject.json) |
| **03** 海外代理 `proxy` | `PROXY` | [YAML](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/proxy.yaml)&thinsp; [LIST](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/proxy.list)&thinsp; [JSON](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/proxy.json) |
| **04** 国内直连 `direct` | `DIRECT` | [YAML](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/direct.yaml)&thinsp; [LIST](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/direct.list)&thinsp; [JSON](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/direct.json) |
| **05** 中国 IP 兜底 `cn-ip` | `DIRECT` | [YAML](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/cn-ip.yaml)&thinsp; [LIST](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/cn-ip.list)&thinsp; [JSON](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/cn-ip.json) |

<!-- /rule-catalog:business -->

**WebRTC 防护优先。** 放在必要技术规则之后、普通公网 DNS 地址例外和上述业务规则之前。

<!-- rule-catalog:protection -->

| 独立防护 | 动作 | 直链 |
| --- | --- | --- |
| WebRTC 探测拦截 | `REJECT` | [YAML¹](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/webrtc-guard.yaml)&thinsp; [LIST](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/webrtc-guard.list)&thinsp; [JSON](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/webrtc-guard.json) |

<!-- /rule-catalog:protection -->

¹ Mihomo 防护使用 `classical`。小火箭与 Surge 共用 LIST，小火箭远程加载和实际拦截待真机验证。[防护范围与限制](docs/WEBRTC-GUARD.md)

[接入说明](docs/CLIENTS.md)　[示例配置](examples/README.md)　[可选格式](docs/FORMATS.md)

<details>
<summary>国内域名如何更新，为什么有些连接仍会走代理？</summary>

国内直连名单随上游更新。宽后缀里存在代理例外时，生成器会从同批[国内明细](docs/MAINTAINING.md#国内直连明细)中补回能区分的名称，你仍可沿用 `direct` 地址。

Mihomo 完整示例的连接与 DNS 策略共用这份名单。一个应用可能访问多个域名或直接连接 IP。排查时请看单条连接的目标、命中规则和实际出站。[在本地查命中或比较两版规则](docs/INSPECT.md)

</details>

<a id="browser-checks"></a>

## 浏览器防护与验收

请让 Codex 在同一节点、同一浏览器配置档内记录接入前后的网页出口、DNS 和 WebRTC 结果，并试用常用的音视频功能。你也可以自行复测。

**[IP 检测](https://ippure.com/)　[DNS 检测](https://ippure.com/DNS-Leak-Detect.html)　[WebRTC 检测](https://ippure.com/Browser-WebRTC-Leak-Detect.html)**

<details>
<summary>各浏览器怎么检查，哪些结果需要单独确认？</summary>

- **Chrome 与 Edge**　由 Codex 检查或安装 [WebRTC Network Limiter](https://chromewebstore.google.com/detail/webrtc-network-limiter/npeicpdbkakmehahjeeohfdhnlpdklia)，选择 **Use my proxy server (if present)**（`disable_non_proxied_udp`），再回读确认。
- **Firefox 与 Safari**　Firefox 核对原生选项。Safari 优先检查网络层的 UDP 与 IPv6 路径。其余浏览器按实际版本逐项确认。
- **实际接管**　规则只处理客户端接管的连接。关闭客户端 IPv6 后系统仍可能绕行。请核查旧规则是否已替换、Claude 请求的实际出站、节点订阅刷新后的分流和恢复方法。未核实的项目标明未验证。

[配置依据](docs/DNS-WEBRTC.md#webrtc-methods)　[完整验收标准](docs/DNS-WEBRTC.md#acceptance)

</details>

<a id="test-results"></a>

<details>
<summary><strong>一次 FlClash 与 Chrome 接入前后的实测对照</strong></summary>

2026 年 11 月 12 日，同一 Chrome 配置档、同一节点的用户试跑。接入前，9 项 WebRTC 探测中有 3 项返回直连 IP。接入后，9 项均未报告泄露。

<picture>
  <source media="(max-width: 767px)" srcset="assets/test-results-2026-11-12-mobile.svg">
  <img src="assets/test-results-2026-11-12.svg" width="1200" alt="本次 Chrome 的 9 项 WebRTC 探测中，返回直连 IP 的项目由 3 项降至 0 项。仅为一次试跑。">
</picture>

- DNS 截图接入前可见国内电信及香港解析器，接入后可见香港 Google 和 Cloudflare。
- 配置从 2,822 条规则、0 个外部资源变为 27 条入口和 5 个远程规则集。15 个节点与 26 个策略组均保留。

**仍有限制。** Safari 探测和全设备 IPv6 接管未通过。订阅刷新返回 HTTP 403，成功刷新后的持久性未验证。[完整测试记录](docs/TEST-RESULTS.md)

</details>

<a id="记得经常更新"></a>
<a id="updates"></a>

## 更新状态

[![自动构建](https://github.com/ryuu-restart/agent-route/actions/workflows/run.yml/badge.svg)](https://github.com/ryuu-restart/agent-route/actions/workflows/run.yml) [![公开规则时效](https://github.com/ryuu-restart/agent-route/actions/workflows/freshness.yml/badge.svg)](https://github.com/ryuu-restart/agent-route/actions/workflows/freshness.yml) [![规则库发布时间](https://img.shields.io/github/last-commit/ryuu-restart/agent-route/release?label=%E8%A7%84%E5%88%99%E5%BA%93%E5%8F%91%E5%B8%83%E6%97%B6%E9%97%B4&color=2d8e76)](https://github.com/ryuu-restart/agent-route/commits/release)

规则每天计划构建，通过校验后发布。建议客户端每 **24 小时** 刷新。请以[公开索引](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/index.json)中的 `generated_at_utc` 为准。超过 **48 小时**，保留已验证的本地副本，按[同步与恢复](docs/SYNC.md)处理。

<details>
<summary>可选格式、维护与许可</summary>

可从索引中的 `format_variants` 查询本次发布提供的 MRS、SRS 和 Surge 纯域名列表。[格式选择](docs/FORMATS.md)

[Agent 接入规范](AGENTS.md)　[DNS 与 WebRTC](docs/DNS-WEBRTC.md)　[维护手册](docs/MAINTAINING.md)　[来源说明](NOTICE.md)　[来源清单](sources.json)　[项目许可](LICENSE)　[上游许可](licenses/)

</details>

<a id="反馈问题"></a>

## 问题反馈

[提交 GitHub Issue](https://github.com/ryuu-restart/agent-route/issues/new/choose) 时请附上系统和客户端版本，并隐去订阅链接、节点地址、凭据和真实 IP。[脱敏说明](AGENTS.md#issue-feedback)
