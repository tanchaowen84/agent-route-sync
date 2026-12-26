<p>
<a id="about"></a>
<a id="agentroute"></a>
<a id="--------"></a>
<picture>
  <source media="(max-width: 767px) and (prefers-color-scheme: dark)" srcset="assets/routes-mobile-dark.svg">
  <source media="(max-width: 767px)" srcset="assets/routes-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="assets/routes-dark.svg">
  <img src="assets/routes.svg" alt="AgentRoute 分流图">
</picture>
</p>

**国内直连，海外走代理，按名单拦截广告。**<br>
AgentRoute 适用于 Mihomo、Surge、Shadowrocket 和 sing-box。<br>
请自备节点。只分流客户端接管的流量。

**[用 Codex 接入](#agent-prompt)**　[手动取规则](#rule-subscriptions)　[VPS](#vps)　[English](#english)

<a id="让我的-agent-接入"></a>
<a id="agent-prompt"></a>

## 快速开始

复制给目标设备上的 **Codex**，先看方案。

```text
请打开 GitHub 仓库
ryuu-restart/agent-route
从 master 分支读取 AGENTS.md，
按文档查阅公开规则索引。

识别当前客户端和生效配置。
保留节点订阅、例外和解析去向。
先给出方案。等我确认后备份，
再替换业务分流和兜底并重载。
按授权实测，报告结果。
列出未验证项和恢复步骤。
```

[接入规范](AGENTS.md)仅限 Codex。刷新节点订阅、外部检测、修改 DNS 或 WebRTC 都须另行确认。

<a id="rule-subscriptions"></a>
<a id="按客户端拿规则"></a>

## 规则直链

[Mihomo](#mihomo) · [Surge](#surge) · [Shadowrocket](#shadowrocket) · [sing-box](#sing-box)

先备份，保留节点订阅、技术规则和个人例外。复制**文件链接**到客户端规则集，按下表替换原业务规则和兜底。首条命中即生效。

| 顺序 | 文件与匹配对象 | 动作 |
| --- | --- | --- |
| 1 | `private` 内网域名 | 直连 |
| 2 | `reject` 广告名单 | 拦截 |
| 3 | `proxy` 海外域名 | 代理 |
| 4 | `direct` 国内域名 | 直连 |
| 5 | `cn-ip` 中国 IP 名单 | 直连 |
| 兜底 | 以上都未命中 | **代理** |

域名缺失或解析结果混合时，先核对[匹配限制](docs/CLIENTS.md#资源与规则语义)。不能确定时走代理。

**[完整示例](examples/README.md)** · [MRS / SRS / DOMAIN-SET](docs/FORMATS.md)

最小示例只加一条广告规则。完整示例包含 DNS 和防护设置，请勿整份覆盖现有配置。

<!-- rule-catalog:clients -->

<a id="mihomo"></a>

### Mihomo / Clash Meta · YAML

[private](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/private.yaml) · [reject](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/reject.yaml) · [proxy](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/proxy.yaml) · [direct](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/direct.yaml) · [cn-ip](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/cn-ip.yaml)<br>
可选 · [webrtc-guard](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/mihomo/webrtc-guard.yaml)（可能影响通话）

最小示例 · [Mihomo](docs/CLIENTS.md#mihomo)

<a id="surge"></a>
<a id="shadowrocket"></a>

### Surge / Shadowrocket · LIST

[private](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/private.list) · [reject](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/reject.list) · [proxy](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/proxy.list) · [direct](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/direct.list) · [cn-ip](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/cn-ip.list)<br>
可选 · [webrtc-guard](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/surge/webrtc-guard.list)（可能影响通话）

最小示例 · [Surge](docs/CLIENTS.md#surge) · [Shadowrocket](docs/CLIENTS.md#shadowrocket)

<a id="sing-box"></a>

### sing-box · JSON

[private](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/private.json) · [reject](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/reject.json) · [proxy](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/proxy.json) · [direct](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/direct.json) · [cn-ip](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/cn-ip.json)<br>
可选 · [webrtc-guard](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/sing-box/webrtc-guard.json)（可能影响通话）

最小示例 · [sing-box](docs/CLIENTS.md#sing-box)

<!-- /rule-catalog:clients -->

<details>
<summary><strong>可选防护的顺序与通话风险</strong></summary>

[WebRTC 防护](docs/WEBRTC-GUARD.md)可能干扰通话。获准后才启用，将 `webrtc-guard` 设为拦截，排在必要技术规则之后、普通公网 DNS 例外及业务规则之前。Mihomo 须用 `classical`。

</details>

<details>
<summary><strong>进阶 · 仅供 Codex 读取的索引</strong></summary>

[接入规范原文](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/AGENTS.md) · [规则总索引](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/index.json)

以下索引不能作为节点订阅导入。

<!-- rule-catalog:indexes -->

[Mihomo](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/mihomo.json) · [Surge](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/surge.json) · [Shadowrocket](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/shadowrocket.json) · [sing-box](https://raw.githubusercontent.com/ryuu-restart/agent-route/master/subscriptions/sing-box.json)

<!-- /rule-catalog:indexes -->

</details>

## VPS

只把 VPS 当节点时，在客户端分流即可。客户端直连走本地网络，VPS 直连走服务器网络。改服务器须单独授权。

| [VPS 示例](docs/VPS.md) | 适用场景 |
| --- | --- |
| [A · 应用出站](docs/VPS.md#a) | 只接指定应用 |
| [B · 代理入站](docs/VPS.md#b) | 隔离管理面和私网 |
| [C · 多出口](docs/VPS.md#c) | 每项业务固定出口 |
| [D · 规则镜像](docs/VPS.md#d) | 同步、校验并保留旧版 |

C 的共享 SOCKS5 入口只允许指定 TCP，**拒绝全部 UDP**。出口故障时，未经授权不得切换备线或改走直连。

<details>
<summary>固定 UDP 目标的限制</summary>

仅在可信单用户主机上，为每个固定目标单独配置[回环端口](docs/VPS.md#c)。不能用它转发任意 UDP 目的地。

</details>

<a id="browser-checks"></a>

## 浏览器防护与验收

按授权核对[实际命中、出口和刷新结果](docs/DNS-WEBRTC.md#acceptance)。DNS 改动可能影响内网解析。外部检测会暴露请求信息，只在同意后访问。

[IP 检测](https://ippure.com/) · [DNS 检测](https://ippure.com/DNS-Leak-Detect.html) · [WebRTC 检测](https://ippure.com/Browser-WebRTC-Leak-Detect.html)

<a id="test-results"></a>

[历史实测及局限](docs/TEST-RESULTS.md)只适用于当时的环境。未测项目请明确标注。

<a id="记得经常更新"></a>
<a id="updates"></a>

## 更新状态

计划每天构建，建议每 24 小时刷新。若[清单](https://raw.githubusercontent.com/ryuu-restart/agent-route/release/manifest.json)超过 48 小时或校验失败，保留上次验证通过的版本。

[同步与恢复](docs/SYNC.md) · [构建记录](https://github.com/ryuu-restart/agent-route/actions/workflows/run.yml) · [时效检查](https://github.com/ryuu-restart/agent-route/actions/workflows/freshness.yml)

<a id="反馈问题"></a>

## 问题反馈

[提交 Issue](https://github.com/ryuu-restart/agent-route/issues/new/choose) 前请[移除敏感信息](AGENTS.md#issue-feedback)。

[维护](docs/MAINTAINING.md) · [来源](sources.json) · [说明](NOTICE.md) · [许可](LICENSE) · [上游许可](licenses/)

## English

**AgentRoute** routes Chinese sites directly, sends overseas traffic through your proxy and blocks listed ads. Bring your own proxy node and use Mihomo, Surge, Shadowrocket or sing-box. Rules apply only to traffic your client handles.

**[Use Codex](#set-up-with-codex)**　[Get rules](#rule-files)　[VPS](#on-a-server)　[中文](#agentroute)

### Set up with Codex

Send this to Codex on the target device.

```text
On GitHub, open
ryuu-restart/agent-route.
Read AGENTS.md on master.
Check index.json on release.

Find my client and profile.
Keep nodes, subscriptions,
exceptions and DNS paths.
Show me your plan and
wait for approval.
Back up the configuration.
Replace routing and fallback
and reload the profile.
Test only as authorized.
List gaps and how to revert.
```

The [setup guide](AGENTS.md) is for Codex only. Get separate approval for subscription refreshes, external tests and DNS or WebRTC changes. Verify rule hits, exits and persistence.

### Rule files

[Mihomo / Clash Meta](#mihomo) · [Surge](#surge) · [Shadowrocket](#shadowrocket) · [sing-box](#sing-box)

Back up first. Keep nodes, technical rules and user exceptions. Copy the [file links](#rule-subscriptions) into your client's rule sets. Replace the old routing rules and fallback. The first match wins.

1. `private` — local domains go direct.
2. `reject` — block listed ads.
3. `proxy` — proxy overseas domains.
4. `direct` — connect directly to Chinese domains.
5. `cn-ip` — connect directly to listed Chinese IPs.

**Use the proxy** for unmatched traffic. Check [domain and DNS limits](docs/CLIENTS.md#资源与规则语义) before relying on IP matches.

[Full examples](examples/README.md) · [MRS / SRS / DOMAIN-SET](docs/FORMATS.md)

Minimal examples add one ad rule. Full examples include DNS and protection settings. Avoid importing them wholesale. The advanced indexes are for Codex only.

The optional [WebRTC guard](docs/WEBRTC-GUARD.md) can disrupt calls. If approved, place it after essential technical rules and before public DNS exceptions and routing rules. Refresh daily. [Keep the last verified copy](docs/SYNC.md) if checks fail or the manifest is over 48 hours old.

### On a server

[One app](docs/VPS.md#a) · [Inbound](docs/VPS.md#b) · [Fixed exits](docs/VPS.md#c) · [Mirror](docs/VPS.md#d)

If the VPS is just your proxy, route on the client. Direct traffic leaves from the routing machine. [Server changes](docs/VPS.md) require separate approval. In C, the shared SOCKS5 inbound accepts only approved TCP destinations and rejects all UDP. Never switch exits or go direct on failure without approval.

<details>
<summary>UDP for fixed destinations</summary>

Use separate loopback ports only for fixed UDP peers on a trusted single-user host. See [C](docs/VPS.md#c).

</details>
