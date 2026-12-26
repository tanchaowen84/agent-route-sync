# 维护与验证

只有仓库所有者授权的工作才可发布；公共读取不授予写权限。消费者操作见 [Agent 入口](../AGENTS.md)。

项目维护规则、公开格式、同步校验工具和执行规范；目标设备的具体配置与验收由使用者的 Agent 负责。接入主流程只规定目标、边界和完成条件，客户端字段、界面与命令由执行者按实际版本核对。[完整示例](../examples/README.md)是可选参考，维护者不承诺逐设备适配。

客户端示例版本用于说明历史证据与功能要求，不是所有使用者必须安装的版本，也不保证未来版本兼容。CI 核心、Action 和开发依赖继续固定以复现测试；规则集格式、Schema 版本和工具最低运行要求仍是接口约束。不要把这些不同用途的版本号一并删除或改成 latest；确需更新测试基线时单独核验。

来源以 sources.json 为登记入口。变更来源时同步核对公开作者、实际输入、许可证原文、处理方式与证据；NOTICE 引用必须对应登记。直接来源许可原文保存在 licenses 并随规则发布；间接贡献者按上游实际生成流程记录，未独立核验的许可明确标注，不能推断再授权。

生成器按每个上游仓库的固定提交下载；跨仓库是一次构建所选的多个快照，不声称它们来自同一时刻。支持普通后缀、domain:、full: 与点前缀；regexp:/keyword: 保持历史跳过行为并在 manifest 统计。其他不合法条目拒绝发布，优化模式不能绕过检查。

开发环境按 requirements-dev.txt 安装固定版本依赖。运行单元测试、优化模式测试、check_contracts.py、原生 validate_native.py；比较同批输入的旧九个数据文件。每日 UTC+8 06:30 计划和手动入口保留。Action 使用完整提交标识，原生工具下载校验 SHA-256。

Linux 和 Windows 在 `test` 中运行离线测试。两者通过后，`build` 和 `validate` 依次运行，无须等 macOS 分配机器。独立的 `macOS compatibility (Intel)` 使用[标准 Intel 运行器](https://docs.github.com/en/actions/reference/runners/github-hosted-runners#standard-runners-for-public-repositories)和同一套测试步骤。Intel 结果只覆盖该架构。未取得机器时记为未运行，实际测试失败时查对应步骤。合并前逐项核对当前提交的三平台、构建和原生验证结果。

| 触发方式 | macOS 检查 | 发布条件 |
| --- | --- | --- |
| PR | 独立运行 | 不发布 |
| master 推送、手动运行 | 独立运行 | 仅 master，构建、验证和 macOS 均成功 |
| 每日定时刷新 | 按计划跳过 | 仅 master，构建和验证均成功，macOS 状态为跳过 |

build 用标准库生成文本，再以固定原生工具编译可选格式，将含全部格式的候选作为一个工件上传，并记录 ID 和最终清单摘要。validate 按 ID 取回产物，核对摘要、实际文件、索引、清单及原生格式。publish 是唯一有写权限的任务，它取同一 ID 的产物，重新检查清单时间（超过 48 小时或超前超过 5 分钟即停止），在独立目录准备提交，逐项核对 Git 实际收录的文件、模式和内容摘要。最后一步才使用写令牌推送这份提交。

release 每次发布都新建无父提交。构建在选上游输入前先记下当时的 release 提交，用该提交的索引做缩水比较。发布前再确认本次工作流使用的源码仍是 master 顶端，更新 release 时由 Git 检查它是否仍在构建所见的位置。首次发布只允许创建尚不存在的引用。只要另一份候选抢先发布，旧候选就失去写入资格。此时应从当前 master 发起新构建，重新比较。已离开分支的规则代不保证能从远端找回，可靠的数据回退依赖本地缓存。源码回退使用正常 revert 并保留公开地址。GitHub 重新运行旧任务会沿用原事件的源码提交。[工作流重跑](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs) · [Git 发布租约](https://git-scm.com/docs/git-push)

[公开时效检查](../.github/workflows/freshness.yml)在 UTC 04:17 和 16:17 独立只读检查滚动清单和索引，失败时查摘要、时钟和最近一次成功的 publish。徽章仅反映上次运行。两个工作流都依赖 GitHub 调度，长期无活动或调度延迟时可[手动只读复核](SYNC.md)。通知取决于仓库和个人设置。发布前失败保留原 release。上游时效告警在发布后执行，单看工作流红绿不能判断规则是否发布。

构建还会拦下三类上游异常，失败时线上旧规则不变：

- 任何一类名单比线上版本减少超过 30%。查看构建中的基准版本、前后条数、来源提交及错误注解。旧的全局 `allow_shrink` 已移除，手动构建也执行同样检查。
- 规则下载、加密 DNS、登录和常用 AI 服务的域名被广告或内网名单命中，或 AI 服务被判成直连。列表在 `scripts/build_rules.py` 开头。
- `www.google.com`、`github.com` 不再出现在海外名单里。

上游超过 14 天没有新提交时，规则照常发布，但 `upstream-freshness` 任务会失败。对照 manifest 的 `source_versions` 核查上游是否停更。

### CN 收录范围变更

[上游调整](https://github.com/gaoyifan/china-operator-ip/pull/68)将未宣告的登记地址分离，[GeoIP 说明](https://github.com/Loyalsoldier/geoip/pull/475)区分了两类名单。仍取 `text/cn.txt`，不合并未宣告地址。关注专网直连、裸地址分流与 sing-box DNS 补集变化。

[生成器](../scripts/build_rules.py)中 `REVIEWED_CN_TRANSITION` 只匹配此次旧 release、上游提交、输入摘要、前后条数和三份文本摘要。基准前进后即失效。首次发布成功并核对后，在后续 PR 删除该临时判断和对应测试。若发布前数据改变，暂停并重新核对两族地址的新增和移除范围、来源、解析与分流样本，再通过代码审查更新精确值。不得仅按数量改写摘要或重打时间戳。

收到反馈后先核实受影响的目标，再检查同类入口、后续阶段及示例。对外反馈使用[脱敏入口](../AGENTS.md#issue-feedback)，具体版本观察放入[可选证据](CLIENT-EVIDENCE.md)。项目维护规则、原生格式、索引、校验和发布。客户端接法由使用者的 Agent 决定。文档检查覆盖格式入口、首页规则地址、浏览器检测入口和仓库内链接。

测试结论按层次记录：单元测试证明对应算法/失败保护，模板约束检查证明声明未自相矛盾，原生检查证明格式与配置被固定核心接受；真实查询路径仍需执行 Agent 在获准设备上验证。新增回归应覆盖违反目标的条件及失败保护，不只检查某字段出现。用未发布的文档试跑时，让 Agent 在报告里标注候选稿。

公开文本不能出现维护者的私有内容。词表（一行一个）放在仓库外，运行测试时用环境变量 `AGENTROUTE_PRIVATE_WORDS_FILE` 指向它；未设置时这项检查跳过，CI 也不设置，所以发布前要在本机跑一次。词表不进仓库，哈希也不行。

Mihomo/sing-box 原生验证可在 Linux CI 执行；Surge 是可选本机原生检查，Shadowrocket 仅文本结构检查。不得将这些结果写成实体 iOS、DNS/WebRTC 泄露或真实 VPN/TUN 流量已通过。

WebRTC 防护独立发布三种格式，不改变五类业务规则的十五个地址。构建从本地维护的端口与关键字生成资源；参考来源、固定提交和 MIT 许可记录在 sources 与 NOTICE。新增条件须验证三种格式的等效匹配、IP 字面量、IPv6、非标准端口边界、模板优先级和同步失败保留。Mihomo 的 classical 规则使用 YAML 和 `DST-PORT`，不转换为 MRS。原生检查读取候选 YAML 的 `payload`，作为内联 classical 规则交给 `mihomo -t` 逐条解析，并单独检查完整模板。Surge 使用 `DEST-PORT`。小火箭共用该文件，远程加载和命中证据单列。[客户端证据](CLIENT-EVIDENCE.md#客户端案例)

保持已发布的规则地址稳定，下游的配置里写的就是这些地址。下游的部署和更新方式由他们自己决定，[VPS 示例](VPS.md)仅演示手动接入、验证和回退，不安装服务或定时任务。

维护账号的安全就是所有下游的安全：开启两步验证，不把写权限交给不受信任的自动化。`master` 已禁止强推和删除。

## 更新项目首页

[GitHub README](../README.md)是唯一首页。中英文提示词、四个客户端索引、18 个直链及最小示例在仓库内维护。用 `scripts/update_rule_catalog.py --write` 更新标记间内容，禁止手改生成区。检查普通及优化模式回归、`scripts/check_contracts.py`、旧锚点和 390px 浅色、深色预览。

```sh
python3 -B scripts/build_site.py ../agentroute-pages
```

[Pages 模板](../site/)只保留旧书签跳转和无脚本 GitHub 入口。输出到新目录，只有 `.nojekyll`、`index.html` 和 `app.js`。不复制提示词、名单或图像。先核对目标主线锚点，再单独获准更新 gh-pages 和 About。保留旧分支历史，分别核对源码、静态分支与规则代，网页回退不动 release。

### VPS 示例回归

[四种用法](VPS.md)使用本地合成数据。常规单测检查片段和 POSIX 镜像，运行时回环测试需显式指向受信任的测试核心，不读取客户端配置。用 1.14.4 对照时，在 POSIX 工作区运行以下命令。确认 A 的实际出站、B 的管理隔离及 A 和 AAAA 分别正常、无记录、报错、超时与混合答案，C 的共享 UDP 拒绝、TCP 和独立固定端口 UDP 出口与故障恢复计数，以及 D 的整代切换和回退。未指定二进制时记录跳过。

```sh
export AGENTROUTE_TEST_SING_BOX="/absolute/path/to/test/sing-box"
python3 -B -m unittest discover -s scripts -v -p 'test_vps*.py'
python3 -O -B -m unittest discover -s scripts -v -p 'test_vps*.py'
```

## 修改规则定义

五类业务规则、WebRTC 防护和 DNS 辅助资源的用途、动作、顺序、格式与路径集中在[规则目录](../scripts/rule_catalog.py)。生成器从这里读取定义。改完目录后运行 `python3 -B scripts/update_rule_catalog.py --write`，更新四份客户端入口、首页客户端直链、Schema 中对应的约束和单文件同步工具内嵌的下载清单。省略 `--write` 会检查这些文件是否一致。旧版 v1 的顺序另有兼容用例。

两次构建对比时固定六个输入、来源版本、公共后缀表和生成时间，核对整个输出目录，包含旧九文件和清单。[只读工具](INSPECT.md)可进一步解释哪份名单变了、一个样本会先命中哪组，以及各客户端验证到了哪一步。

### 国内直连明细

上游可能用一个大后缀代替许多具体域名。若 `direct-list.txt` 给出 `cn`，而 `proxy-list.txt` 要求 `google.cn` 走代理，单独使用直连名单的下游就无法表达这个例外。生成器仍然去掉宽后缀，再从与 `private.txt` 同仓库、同提交的 `geolocation-cn.txt` 恢复更具体的名称。六份输入仍生成五类业务规则。

1. 只处理因下级代理条目而删除的直连后缀。若该后缀本身或其上级已指定代理，跳过这棵子树。只考虑更具体且未命中原直连集的名称。
2. 接受无标签或只有 `@cn` 的 `full:` 和 `domain:`。前者只匹配本名。其他标签按风险标记处理，包括广告、遥测、混合标签和未知标签。保留正则、关键字的跳过统计。损坏的域名、未知行格式或明细不足会中止构建。
3. 排除[公共后缀与平台边界](PUBLIC-SUFFIX.md)、防护关键字，以及和内网或代理名单冲突的候选。拒绝规则或风险标签覆盖本名时不补入。若冲突仅在下级，则只保留本名的精确匹配，不自动生成 `www` 等子域。明细筛选不重写已有广告、遥测或主直连名单。
4. 结果并入 `direct` 的主格式、兼容格式及可选格式。引用该集的 DNS 策略随同更新。保留 Mihomo 的 `cn-ip,no-resolve` 与默认代理，域名未命中且没有真实 IP 时仍可能使用默认代理。

`manifest.json` 的 `domestic_details` 记录未标风险的多标签条目数、风险名称数、被移除的父域数、补入的精确与后缀数、其中收窄为精确的数量以及 PSL 摘要。`index.json` 的 `domestic_coverage` 单独追踪明细条目数、最终直连集里以 `.cn` 结尾的去重名称数和其中的后缀数。这三项至少各 1,000 条。上一代已有计数时，任一项减少超过 30% 会停止生成。单独核对后缀数可以发现名单条数不变但大量子域失去覆盖的情况。旧 v1 发布可用 `--historical` 复查。

构建和校验都会对照三种主格式的域名规则，按优先级核对[关键样本](../scripts/check_routes.py)。样本只用于断言，不参与规则生成。回归时先检查来源提交、同代名单的冲突及标签变化。输入、覆盖和样本校验通过后才写入目标目录。对已有本地目录逐文件替换，最后写清单。对外发布仍由独立验证与发布任务负责。

## 为同一版文本生成试用格式

先运行 `scripts/build_rules.py` 得到 `generated/`。选择新的输出目录，使用与 CI 相同版本的 Mihomo 1.19.32、sing-box 1.14.4 执行以下命令。

```sh
python3 -B scripts/build_variants.py --source generated --output candidate --mihomo /path/to/mihomo --sing-box /path/to/sing-box
python3 -B scripts/check_contracts.py --generated candidate --require-variants
python3 -B scripts/check_public_suffixes.py --generated candidate
python3 -B scripts/validate_native.py --generated candidate --mihomo /path/to/mihomo --sing-box /path/to/sing-box
```

完整候选有 16 条可选格式记录。三份旧域名文件得到复用，因此实际新增 13 个文件。检查会从当代文本重新编译参考文件，用原生工具解开参考与候选并比较内容。Mihomo 的 classical 防护继续从 YAML 验证。旧代、文本构建和完整候选都可用普通 `--generated` 检查；发布任务要求 `--require-variants`，缺少新格式会失败。[可选格式](FORMATS.md)

## 构建与原生验证

```sh
python3 -B -m unittest discover -s scripts -p 'test_*.py'
python3 -B scripts/check_contracts.py
python3 -B scripts/build_rules.py
python3 -B scripts/check_contracts.py --generated generated
python3 -B scripts/check_public_suffixes.py --generated generated
# 需要 PyYAML 6.0.3，以及自己核验过的官方可执行文件：
python3 -B scripts/validate_native.py --mihomo /path/to/mihomo --sing-box /path/to/sing-box
# Linux / macOS 需要 dig。测试只在本机回环地址监听。
python3 -B scripts/check_sing_box_dns.py --sing-box /path/to/sing-box
```

另在完整候选目录上运行 `python3 -B scripts/check_route_failure.py --generated candidate --sing-box /path/to/sing-box`。它在回环接口上使用候选防护规则、合成冲突名单和两台模拟 HTTP 代理，分别验证 TCP 拒绝、代理 502 与恢复、缺文件启动失败。反例故意替换代理名单，确认能观察到错误直连，再恢复。未覆盖真实 UDP、浏览器、订阅服务器或系统隧道。

DNS 检查用合成 DNS 答案和两个本地接收端，检查 sing-box 1.14.4 对名单外域名和裸 IP 选择的出口。测试通过表示复现了[示例说明](../examples/README.md)中的行为，包括双栈混合域名可能有一路直连。

文档检查使用固定版本的 lychee 离线核对本地链接、章节和图片。公共后缀检查读取仓库内固定版本的表，报告广告与内网名单是否会覆盖整个公共后缀。原生检查另外让 sing-box 对编译后的七份资源运行命中与不命中样本，含国内入口与代理例外。[公共后缀结果判读](PUBLIC-SUFFIX.md)

无参数的合约检查使用测试数据并核对公开文档。带 `--generated` 的检查读取指定目录里的真实文件，核对五类业务规则的顺序、动作、路径，以及索引、清单和文件摘要。复查早期 v1 发布时，可用 `--generated <目录> --historical` 识别当时尚未提供的可选资源。CI 对新发布执行当前契约。维护验证环境按 `requirements-dev.txt` 安装，包括日期时间和 URI 格式检查所需的依赖。构建使用 Python 3.9+ 标准库，原生检查另外使用 PyYAML，同步工具需要 3.11+。本地运行这些命令无需项目密钥或 sudo。

数据来源为 Loyalsoldier 的 [v2ray-rules-dat](https://github.com/Loyalsoldier/v2ray-rules-dat)（direct / proxy / reject）、[domain-list-custom](https://github.com/Loyalsoldier/domain-list-custom)（private 与国内直连明细）和 [geoip](https://github.com/Loyalsoldier/geoip)（中国 IP）。固定 URL 和每次输入摘要写入 manifest。海外原文 `proxy-source.txt` 与国内冲突清洗来自同一批下载。保留本仓库 [GPL-3.0 LICENSE](../LICENSE) 和来源说明。

提交问题请提供脱敏的环境、版本、generation、错误分类与复现步骤，不附节点密码、订阅令牌、浏览器 Cookie 或原始业务日志。
