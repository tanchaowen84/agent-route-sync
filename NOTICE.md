# 来源、作者与许可声明

数据登记见 [sources.json](sources.json)。本项目 LICENSE 不替代上游各自的版权与许可声明。

本项目对上游数据进行冲突清理、精确/后缀保留、公网 IP 筛选和格式转换，不暗示上游背书。

## Loyalsoldier/surge-rules

- Author: Loyalsoldier
- Role: historical
- Project: https://github.com/Loyalsoldier/surge-rules
- Declared license: GPL-3.0
- Evidence: https://github.com/Loyalsoldier/surge-rules/blob/master/README.md
- License: https://github.com/Loyalsoldier/surge-rules/blob/master/LICENSE
- Preserved original: [licenses/Loyalsoldier-surge-rules-LICENSE.txt](licenses/Loyalsoldier-surge-rules-LICENSE.txt)

## Loyalsoldier/v2ray-rules-dat

- Author: Loyalsoldier
- Role: direct
- Project: https://github.com/Loyalsoldier/v2ray-rules-dat
- Declared license: GPL-3.0
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/README.md
- License: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/LICENSE
- Preserved original: [licenses/Loyalsoldier-v2ray-rules-dat-LICENSE.txt](licenses/Loyalsoldier-v2ray-rules-dat-LICENSE.txt)

## Loyalsoldier/domain-list-custom

同一提交的 `private.txt` 用于内网规则，`geolocation-cn.txt` 用于恢复因代理例外而失去覆盖的国内明细。后者由上游[导出流程](https://github.com/Loyalsoldier/domain-list-custom/blob/d176f1e11686d83dd790fa6bf171096d1d95af7c/.github/workflows/build.yml#L47-L60)从 v2fly/domain-list-community 生成。AgentRoute 筛除有冲突、带风险标签或范围过宽的明细。若冲突仅来自下级域名的拒绝规则或风险标签，则将该后缀收窄为精确匹配。

- Author: Loyalsoldier
- Role: direct
- Project: https://github.com/Loyalsoldier/domain-list-custom
- Declared license: MIT
- Evidence: https://github.com/Loyalsoldier/domain-list-custom/blob/master/README.md
- License: https://github.com/Loyalsoldier/domain-list-custom/blob/master/LICENSE
- Preserved original: [licenses/Loyalsoldier-domain-list-custom-LICENSE.txt](licenses/Loyalsoldier-domain-list-custom-LICENSE.txt)

## Loyalsoldier/geoip

- Author: Loyalsoldier
- Role: direct
- Project: https://github.com/Loyalsoldier/geoip
- Declared license: CC-BY-SA-4.0, GPL-3.0
- Evidence: https://github.com/Loyalsoldier/geoip/blob/master/README.md
- License: https://github.com/Loyalsoldier/geoip/blob/master/LICENSE
- License: https://github.com/Loyalsoldier/geoip/blob/master/LICENSE-GPL
- Preserved original: [licenses/Loyalsoldier-geoip-LICENSE.txt](licenses/Loyalsoldier-geoip-LICENSE.txt)
- Preserved original: [licenses/Loyalsoldier-geoip-LICENSE-GPL.txt](licenses/Loyalsoldier-geoip-LICENSE-GPL.txt)

## v2fly/domain-list-community

- Author: v2fly
- Role: indirect
- Project: https://github.com/v2fly/domain-list-community
- Declared license: MIT
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml
- License: https://github.com/v2fly/domain-list-community/blob/master/LICENSE
- Preserved original: [licenses/v2fly-domain-list-community-LICENSE.txt](licenses/v2fly-domain-list-community-LICENSE.txt)

## felixonmars/dnsmasq-china-list

- Author: felixonmars
- Role: indirect
- Project: https://github.com/felixonmars/dnsmasq-china-list
- Declared license: Not independently classified; refer to upstream terms
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml

## gaoyifan/china-operator-ip

- Author: gaoyifan
- Role: indirect
- Project: https://github.com/gaoyifan/china-operator-ip
- Declared license: MIT
- Evidence: https://github.com/Loyalsoldier/geoip/blob/master/config.json
- License: https://github.com/gaoyifan/china-operator-ip/blob/master/LICENSE

## gfwlist/gfwlist

- Author: gfwlist
- Role: indirect
- Project: https://github.com/gfwlist/gfwlist
- Declared license: LGPL-2.1
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml
- License: https://github.com/gfwlist/gfwlist/blob/master/COPYING.txt

## cokebar/gfwlist2dnsmasq

- Author: cokebar
- Role: indirect
- Project: https://github.com/cokebar/gfwlist2dnsmasq
- Declared license: GPL-3.0
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml
- License: https://github.com/cokebar/gfwlist2dnsmasq/blob/master/LICENSE

## easylist/easylist

- Author: easylist
- Role: indirect
- Project: https://github.com/easylist/easylist
- Declared license: Not independently classified; refer to upstream terms
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml

## easylist/easylistchina

- Author: easylist
- Role: indirect
- Project: https://github.com/easylist/easylistchina
- Declared license: Not independently classified; refer to upstream terms
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml

## AdguardTeam/AdGuardSDNSFilter

- Author: AdguardTeam
- Role: indirect
- Project: https://github.com/AdguardTeam/AdGuardSDNSFilter
- Declared license: GPL-3.0
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml
- License: https://github.com/AdguardTeam/AdGuardSDNSFilter/blob/master/LICENSE

## Peter Lowe

- Author: Peter Lowe
- Role: indirect
- Project: https://pgl.yoyo.org/adservers/
- Declared license: Not independently classified; refer to upstream terms
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml

## Dan Pollock

- Author: Dan Pollock
- Role: indirect
- Project: https://someonewhocares.org/hosts/
- Declared license: Not independently classified; refer to upstream terms
- Evidence: https://github.com/Loyalsoldier/v2ray-rules-dat/blob/master/.github/workflows/run.yml

## Niklaus88/Clash-Config

- Author: Niklaus88
- Role: reference; locally maintained WebRTC common-probe rules
- Project: https://github.com/Niklaus88/Clash-Config
- Declared license: MIT
- Evidence: https://github.com/Niklaus88/Clash-Config/blob/afcae376a52824864970a68c5aa0e24a38444563/clash-script.js#L185
- Preserved original: [licenses/Niklaus88-Clash-Config-LICENSE.txt](licenses/Niklaus88-Clash-Config-LICENSE.txt)

采用其常见 STUN 端口和域名关键字条件，在本项目中维护并生成三种原生格式。未引入其 DNS、代理组、应用放行例外或可执行覆写脚本；构建时不下载或执行该项目代码。它不是完整 WebRTC 协议识别或任意设备防泄露保证。
