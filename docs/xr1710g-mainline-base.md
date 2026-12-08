# XR1710G：ImmortalWrt master 主线迁移记录（2026-12-08）

## 基线

- `immortalwrt/master` `15ea57669e`（kernel 6.18.66，mt76 `2026-10-28` / `0936617d`）
- 设备支持来自官方 `target/linux/airoha/image/an7581.mk` 的
  `Device/gemtek_xr1710g-ubi`
- 分支：`mainline-base`（`kaiwater/ImmortalWrt-for-Gemtek-brightspeed`）

## 保留的 custom 层

- `custom/`（`config.fragment`、`files`、`uci-defaults`）与 `1710-ubi.config`
- 板级包：`luci-app-airoha-npu`（含 OPP/boost 修复）、`luci-app-airoha-flowsense`、
  `luci-app-w1700k-fancontrol`、`luci-app-mlo`、`luci-app-wifi7`、
  `luci-app-netspeedtest`、`fastfetch`、`lucky`、`oaf`
- mt76 17 个补丁（fanboy NPU/txfree + NoTengoBattery/hurryman +
  `9994/9996/9997/129/0219`）
- airoha 内核补丁 18 个（`YYH-203/204/914/914b`、`745/746`、`939/940`、
  `960/961/962`、`992`、`998`、`999`）
- `package/net/openclash-core`（固定 mihomo 内核）
- DTS：官方拆分布局 + PCIe0 Gen3 / PCIe2 Gen2 + `wait-for-pcie0-perst` + `scu`；
  `an7581.dtsi` 采用 fanboy 版（cpufreq `chip-scu` 寄存器 + 1250–1400 turbo OPP +
  HSUART/SPI 频率）
- 设备块：compat 2.0、`SUPPORTED_DEVICES`、应用包、`chainload-uboot` artifact
- build stamp（`include/version.mk`、`include/image.mk`、
  `package/base-files/files/etc/openwrt_release`）

## 构建中修掉的问题

1. `golang-bootstrap` 不能在 linux/arm64 自编 → 使用
   `CONFIG_GOLANG_EXTERNAL_BOOTSTRAP_ROOT="/opt/go-bootstrap"`
2. `openclash-core` 旧 Makefile 的 tarball 解包与版本号问题 →
   `PKG_VERSION=2026.10.12` + 显式 `Build/Prepare`
3. `kmod-mt7996e` 缺少 `kmod-nf-flow` 依赖（NPU 补丁引入 `nf_flow_table.ko`）
4. cpufreq 未绑定：mainline 的 `an7581.dtsi` cpufreq 节点缺 `chip-scu`/`mcucfg`
   寄存器，OPP 只到 1.2G → 换用 fanboy 的 `an7581.dtsi`
5. mainline 的 `/etc/init.d/cpufreq` 不处理 `boost` → 新增
   `S14cpufreq-boost`（先开 boost，再由 S15 应用 `maxfreq0`）

## 实机验证（2026-12-08）

- 版本：`ImmortalWrt mainline XR1710G SNAPSHOT r0-15ea576 … master 15ea5766`
- kernel 6.18.66，board `gemtek,xr1710g-ubi`，compat 2.0
- PCIe 2 × MT7996，WAN 10000 Mb/s
- NPU fw 0.1111（官方 linux-firmware 20261124）
- CPU 1.4 GHz（cpufreq-dt + boost）
- 5G ch52 160 MHz EHT160，2×2 EHT-MCS11，2401.9 / 2401.9 Mbps
- PPE entries 113 / bind 1
- dmesg 无 SER / 复位 / 固件崩溃 / RCU stall
- 内网测速 **1711 / 1691 Mbps**
- OpenClash、passwall、xray 正常运行

## NPU 固件对比

| | 0.8 | 0.1111 |
|---|---|---|
| 来源 | `zhengping-zhang/airoha-npu` 单提交 test build（2026-10-21） | 官方 linux-firmware 20261124 |
| 内部标记 | `TLB7.7.0.0_v08` | `TLB7.7.0.0_v03` |
| 特征串 | 多出 `L4S_SET_*`、ECN、`NPU boot successfully flag` | 精简发布构建 |
| 文件 | rv32 125,832 B / data 3,092 B | rv32 122,336 B / data 3,084 B |

两者功能字符串一致，无公开 changelog、无编译日期。0.1111 实测 1.7G，
维持官方版本，不采用 test build。

## 无线 txpower 与 iPhone 关联失败（2026-12-09）

- 现象：iPhone 18（随机 MAC）反复出现
  `IEEE 802.11: did not acknowledge association response`；SAE 认证成功、
  `association OK` 后立即 `deauthenticated`
- 对比：mainline 的 `iw reg get` 对 CN `5150-5350` 报 **30 dBm**；
  fanboy 镜像使用同版本 `wireless-regdb 2026.09.03` 时是 **20 dBm DFS**
- 原因：mt7996 默认 30 dBm，近距离客户端接收饱和，收不到 association response
- 处理：`wireless.radio1.txpower='20'`；`iw ... set txpower fixed 2000` 后
  立即关联成功（2401.9 / 2401.9 Mbps，signal -43）
- 兜底：`custom/files/etc/uci-defaults/99-wifi-txpower`，恢复出厂时若未设置
  txpower 则写入 20
- 待查：同 regdb 版本下，mainline 为什么把 CN DFS 频段报成 30 dBm
  （可能是 cfg80211/驱动 reg 规则差异）
