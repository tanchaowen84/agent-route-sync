# 在 VPS 上用 AgentRoute

[VPS 上的一个应用](#a) · [已有入站](#b) · [固定出口](#c) · [静态镜像](#d) · [返回首页](../README.md)

客户端能独立分流。VPS 只提供节点时，服务器无需调整。也可以单独在 VPS 分流，或让客户端先决定哪些请求送到 VPS，再由服务器选择出口。客户端的 DIRECT 从本地上网，服务器的 DIRECT 使用 VPS 网络。两端都要记录首条命中和实际出口。D 只提供文件，不转发流量。

**动手前**，单独确认服务器、应用、入站、允许的目的地、出口和变更窗口。保留独立控制台、SSH 和原有管理路径。备份持久配置、权限、服务启动参数及当前规则目录，先在副本检查。没有救援入口就不要远程重载。示例中的标签、端口、文档地址和 `.example` 域名须换成核实值。已有同名项先解决冲突。

### 取本地规则

A、B 的 sing-box 示例按工作目录读取 `sing-box/*.json`。从源码根目录用 Python 3.11+ 同步到专用缓存，正式服务按[同步与恢复](SYNC.md)使用已验证的固定目录，旧版另存以便恢复。

```sh
python3 scripts/sync_rules.py sync --format sing-box --output ./rules-cache
python3 scripts/sync_rules.py verify --output ./rules-cache
```

确认 `freshness` 为 `fresh`，所需文件齐全。把 `directory` 的绝对路径填入 `RULES`。同步失败、`held` 或缺资源时保留现用版，冷启动无已验版本就停。不要让运行服务依赖可能被同步工具回收的旧缓存。

<a id="a"></a>

## A　只让指定应用走代理

[sing-box 配置](../examples/vps/app.json)适合可信的单用户主机。先确认 `127.0.0.1:18081` 已有你控制的 HTTP 代理，`18080` 空闲。仅在指定应用内设置 HTTP/HTTPS 代理为 `http://127.0.0.1:18080`。回环端口也能被同机其他用户访问，多租户环境须先隔离。

```sh
sing-box check -D "$RULES" -c "$PWD/examples/vps/app.json"
# 仅在获准的独立实例中前台运行，Ctrl-C 停止
sing-box run -D "$RULES" -c "$PWD/examples/vps/app.json"
```

示例按五类规则分流，未命中走 `PROXY`，直连域名使用服务器本地解析。只覆盖遵守代理设置的 TCP 请求。用该应用和一个未指定应用对照，记录代理、直连、广告和兜底样本。恢复时还原该应用代理设置并停本次实例。应用自动绕过、UDP、QUIC 或核心退出后的行为须另验。

[Mihomo 示例](../examples/vps/mihomo.yaml)使用同一对端口。另建 `--format mihomo` 缓存，以对应目录运行 `mihomo -t -d "$RULES" -f "$PWD/examples/vps/mihomo.yaml"`。不要同时启动两个示例。只验证配置可解析，实际路径需在目标环境复查。

<a id="b"></a>

## B　给已有代理入站分流

[sing-box 片段](../examples/vps/inbound.json)只面向已鉴权的 `clients` 入站。保留监听、认证和管理入站，合并 `route.rule_set`，在原有放行规则**之前**按顺序分别插入 `dns.rules` 和 `route.rules`，两组缺一不可。沿用已核实的 `DIRECT`、`PROXY` 出站及 `trusted-dns` 解析器，不新增公网监听。

- 默认拒绝，示例只放行两个核准域名的 TCP 443。分别要求精确域名和对应规则集**同时**命中。业务地址固定到已核验的公网目标，防止上游再次按域名解析。现场要同时替换域名、固定目标及管理地址，并确认 TLS、Host 和出口服务接受该目标。名单变化或域名不符会拒绝。
- 禁用该入站的 UDP，拒绝广告、内网域名、本机、私网、链路本地、云元数据和管理目标。不要复用桌面的 private、LAN 或 DNS 直连。补齐本机**全部**公网与内网地址、面板、管理域名、端口及云厂商特殊网段。独立出站 ACL 也要限制这两条路径，禁止通往管理网。不要用示例地址充当现场隔离措施。
- 片段按 sing-box 1.14.4 验证。让 `resolve` 经过 DNS 规则，不给它指定绕过规则的 `server`。每次向可信解析器分别查询 A 和 AAAA，不复用本机缓存。任一族报错或超时就停止，任一地址受限也拒绝。固定目标始终独立核准，绝不从答案里任选地址。
- 成功但无该族地址（NOERROR / NODATA）允许合法单栈。DNS 规则仅为这种空结果填入内部标记 `192.0.2.254` 或 `2001:db8::fffe`。放行需要两族均有结果，两个标记同时出现则拒绝。保留这两个标记和固定目标覆盖，标记不用于拨号。只用能提供完整终态答案的可信解析器，若其把错误伪装成空答、改写结果或只查单族，不启用此路径。
- 缺域名、无法固定目的地或隔离不足时不要放行。用合法单栈和双栈、任一族 SERVFAIL 或超时、私网混合、未知域名与 UDP 验收。拒绝时核对两个出口都没有请求，再确认管理连接不受影响。

<a id="c"></a>

## C　不同业务用不同出口

[sing-box 片段](../examples/vps/egress.json)给可信业务入站 `jobs` 使用。把两个 SOCKS5 出站追加到既有出站，或复用两个核实过的固定标签。按顺序前置路由，保留优先级更高的安全限制。不要借此绕过 B。仅接受携带目标域名的 **TCP**。`billing.example` 只走 `billing-exit`，`build.example` 只走 `build-exit`，其他请求一律拒绝。

**共享 SOCKS5 入口拒绝全部 UDP。** 在 sing-box 1.14.4 上，同一个 UDP ASSOCIATE 可能让后续目标沿用首包出口，连未知域名也能漏过。不要给这两条域名规则开放 UDP，也不要依赖应用每次重建关联。

只在可信单用户主机、应用能指定固定 UDP 对端、两条上游都支持 UDP 时，可另行选用[固定 UDP 端口](../examples/vps/fixed-udp.json)。先核实端口空闲和实际目标，再追加两个回环入站并在旧放行规则前插入对应路由，沿用前述两个 SOCKS5 出站。

- 把账单应用的 UDP 对端设为 `127.0.0.1:19181`，固定发往 `billing.example:443`。构建应用使用 `127.0.0.1:19182`，固定发往 `build.example:443`。
- 这两个端口只收原始 UDP 数据。入站类型 `direct` 在这里负责固定目标，出站仍按入口标签绑定。端口不会鉴别应用、识别包内域名或保留任意原始目的地。同机其他进程也能发送。不能隔离使用者、应用需要任意目标或协议无法适配时，不加该片段。

**未授权备线就让请求失败。** 检查出口组和应用重试策略，不允许自动改走其他出口或 DIRECT。严格要求核心停机也防直连时还需单独授权的应用或主机出站限制。

用同一 SOCKS5 UDP 关联交替发两个业务和未知目标，交换顺序复测，所有出口应零接收。另测 TCP 和可选固定 UDP 端口，记录目标、回包和出口计数。模拟一端断链与原端口恢复，另一端应持续可用，备线与直连均为零。UDP 丢包可能无报错，须核对接收端。恢复并重新加载后复测。[故障验收](DNS-WEBRTC.md#proxy-failure)

[Xray 映射片段](../examples/vps/xray.json)仅示意 `jobs` 的两条 TCP 路由和末尾拒绝，未提供固定 UDP 端口映射。合并时保留原默认出站和认证配置。它没有直接加载本项目的 YAML、LIST、JSON 或 SRS。这里只做结构对照，需用目标版 `xray run -test -config merged.json` 核实完整配置，再单独实测路由。未验证 Xray 内核运行。

**B / C 恢复**　先对合并后的完整副本运行 `sing-box check -D "$RULES" -c "$PWD/merged.json"`，再按授权用原服务管理器重载。若管理连通、原用户、策略或出口异常，立即恢复本次修改前的配置和目录引用，重载后复查管理路径与原业务。不要替换整份服务配置。

<a id="d"></a>

## D　只托管静态规则

常规客户端优先用[原订阅](../README.md#rule-subscriptions)。`sync_rules.py --format all` 是文本缓存，不能当完整镜像。需要整代分发时，[POSIX 示例](../examples/vps/mirror.py)复用仓库下载、锁、时效及完整合约校验。使用装好 [开发依赖](../requirements-dev.txt) 的 Python 3.11+，从源码根运行。以可信来源核实 release 分支的完整 40 位 SHA，填入 `SHA`，不能填 master 提交。

```sh
export PYTHONPATH="$PWD/scripts:$PWD/examples/vps"
python3 -c 'import mirror,sys; print(mirror.activate("./mirror", sys.argv[1]))' "$SHA"
```

示例固定该 SHA 下载清单和全部文件，校验时间、路径、摘要、索引、兼容文件、许可和可选格式。校验通过后原子替换 `mirror/current` 符号链接。记录结果中的 `previous`，保留旧目录。下载失败或损坏时不切换，首次失败不提供服务。目录需由维护者独占写入，网页服务只读。

只把 `current/` 映射到静态服务。可在隔离目录前台预览，完成后 Ctrl-C 停止。对外还需独立授权、HTTPS、访问控制、禁止目录列表及检查缓存策略。

```sh
python3 -m http.server 18090 --bind 127.0.0.1 --directory ./mirror/current
```

例如回读 `http://127.0.0.1:18090/mihomo/direct.yaml`，按同一清单核对摘要。镜像保留原文件及索引中的公开 URL。要使用镜像，请在客户端显式替换**资源前缀**并保留子路径。切换期间多次请求可能跨代，严格同代时锁定目录并逐文件复核。不要公开缓存根目录、锁、配置或备份。

恢复时先暂停更新，用留存的 `previous` 值填入 `OLD_SHA`。下列调用只验证本地旧版并切回，可恢复已过期的旧版，须说明时效风险。再回读并核对客户端加载。单独保留能回到原订阅的配置。本例不自动刷新、清理旧目录或解除回退。

```sh
python3 -c 'import mirror,sys; print(mirror.activate("./mirror", sys.argv[1], rollback=True))' "$OLD_SHA"
```

路由器仅适用于实际执行分流且能保留管理入口的网关。容器要区分容器与宿主机的回环地址，按需只读挂载已校验规则。均不默认接管整个网络。
