# XR1710G：迁移到 fanboy 6.18.66 预演报告

日期：2026-12-04
预演基线：`OpenWRT-fanboy/OpenW1700k` `ubi2` @ `5b5fc0b16d`（kernel **6.18.66**，mt76 `0936617d`）
用途：只做 rebase/冲突与补丁顺序验证，**未编译、未刷机**。

## 1. 结论

- fanboy `ubi2` 已经包含 **XR1710G 设备支持**（`gemtek_xr1710g-ubi`、`an7581-gemtek-common.dtsi`、
  board.d、ubootenv、风扇等），所以 **pbodq2 的 20 个移植提交可以整体丢弃**。
- 我们 pbodq2-base 上的 **33 个 overlay 提交全部可以应用到 6.18.66**：
  - 仅 `target/linux/airoha/image/an7581.mk` 一处需要跳过（上游设备块已存在），
  - 其余 0 冲突。
- 全部 mt76 补丁（fanboy 自带 10 个 + 我们的 5 个）在 `0936617d` 上按序 **15/15 OK**。
- 迁移后仍需补一件事：把 XR1710G 设备块标成 `DEVICE_COMPAT_VERSION 2.0`（已在预演分支完成）。

## 2. 预演方法

1. `git clone --depth 1 --branch ubi2` fanboy 到本地临时目录；
2. 从 pbodq2-base 导出 33 个 overlay 提交（`8b28a83c..pbodq2-base`）为 patch；
3. 第 1 个提交排除 `target/linux/airoha/image/an7581.mk` 后应用，其余 32 个
   `git am --3way`；
4. 在预演树上补 `DEVICE_COMPAT_VERSION 2.0`；
5. 下载 `openwrt/mt76@0936617d` 源码，按文件名顺序应用本分支全部 mt76 补丁。

结果：33 个提交全部落地，0 冲突；mt76 15 个补丁全部成功。

## 3. 补丁差异（相对 pbodq2 基线）

### 3.1 保留（我们的 mt76 回填）

```
129   retry NPU re-init after L1 SER
9994  set skb device for NPU RX
9995  advertise beacon protection
9996  restore operating channel after L1 SER
9997  send Beacon rate table again after full reset
```

### 3.2 fanboy 自带的 mt76 补丁（不能完全替代旧回填）

```
0001  token/NPU debugfs counters
0003  replace direct WTBL access with MCU for station statistics
0005  finish partial txfree batches
0006  reclaim lost txfree tokens
0007  bypass NPU for 5GHz when 6GHz active
0008  offload 5GHz via WDMA0
0010  enable firmware txpower limit
0011  refresh power limits on txpower changes
100   mt76x02 restart mac_work after channel change
101   mt76x2u limit TX A-MSDUs to 3 kB at SuperSpeed
```

> **修正（评审反馈）**：fanboy 的 0005/0006/0007/0008 并不能完全替代
> `NoTengoBattery` 握手补丁和 `hurryman-9990/9991/9992`。预演分支已把这 4 个
> 补丁恢复到 `package/kernel/mt76/patches/`，与 fanboy 的 10 个补丁一起按序应用，
> 共 **19 个补丁全部 OK**（在 mt76 `0936617d` 上逐条验证）。
> 运行时仍需确认 rx 负载、6 GHz 与 TX-free 行为没有回退。

### 3.3 需要单独确认的板级内核补丁

pbodq2 基线（Morgan 的 20 个提交）里这些补丁在 fanboy 6.18.66 **不存在**，
**预演分支已恢复**（提交 `258c9b6`），但必须实机验证：

```
YYH-203 pinctrl: fix pcie reset pins
YYH-204 pinctrl: mux requested AN7581 pins as GPIO
YYH-220-11 phy: initialize USB2 SerDes for PCIe   ← 已移除
YYH-914  PCI: mediatek-gen3: configure EN7581 link before PERST
YYH-914b PCI: mediatek-gen3: coordinate EN7581 dual-HIF PERST
```

**YYH-220-11 在 6.18.66 上不可用**：它引用的 `drivers/phy/airoha/phy-airoha-usb.c`
已不存在（7 个 hunk 全部失败）。移除后，按 OpenWrt 顺序重放
generic + Airoha 共 **785/785** 个内核补丁通过（评审在哈希匹配的 Linux 6.18.66
源码上独立验证）。PCIe2 在新 SCU SerDes 路径上的实际链路表现仍需上板验证。

fanboy 自带 `256-02 clk-en7523 PCIe PERSTOUT`、`202-25 pinctrl pon_alt` 等，可能已覆盖部分功能。
**必须在 6.18.66 上逐项验证**（PCIe 枚举、10G WAN、NPU mailbox、USB2/SerDes），再决定是否回填。

我们自己的 `746-net-pcs-airoha-extend-rx-calib-to-pon.patch` 已保留。

## 4. 设备块与配置

- 预演分支已给 `gemtek_xr1710g-ubi` 增加：

```make
DEVICE_COMPAT_VERSION := 2.0
SUPPORTED_DEVICES += gemtek,xr1710g
DEVICE_COMPAT_MESSAGE := Partition table has been changed ...
```

  否则新镜像按 1.0 生成，与当前设备（2.0）不一致。
- LuCI/应用包继续由 `custom/config.fragment` 带，设备块保持上游的精简包集合。
- `1710-ubi.config` 是在 6.18.60 上生成的，迁移后需要跑一次
  `make defconfig` 对齐 6.18.66 的新/旧符号；预计会有少量增删。
- feeds：保留我们的 `feeds.conf.default`（immortalwrt）+ `patches/feeds`，
  在 fanboy 树上重新 `feeds update -a && feeds install -a`。

## 5. XR1710G PCIe DTS 修订

评审发现原快照的 XR1710G DTS 缺少 PCIe2 的启用等待逻辑。已在
`an7581-gemtek_xr1710g-ubi.dts` 补上：

```
&pcie0  -> Gen3
&pcie2  -> Gen2, airoha,wait-for-pcie0-perst, airoha,scu = <&scuclk>
```

评审侧已编译 DTB 并反编译核对（PCIe0 Gen3 / PCIe2 Gen2）；实际链路仍需冷启动验证。

## 6. 升级安全：Wi-Fi 校准数据保护

主线修复 `fb742de8e512`（PR #26928，EEPROM 短读时保留原 UBI 卷，避免升级写入损坏
Wi-Fi 校准）已包含在 fanboy `ubi2` 中（`compare`: ahead_by=195, behind_by=0）。
因此迁移到 6.18.66 的升级路径具备该保护；仍建议刷机前按约定备份配置与固件。

## 7. 构建前检查清单

1. YYH/PCIe/PHY 补丁是否需要回填（见 §3.3）。
2. `make defconfig` 后检查 `.config` 差异：被移除的符号、新增的默认包。
3. feeds 安装后确认 passwall / xray / xray-plugin / smartdns-ui / OAF / lucky 均可用。
4. 版本串与文件名时间戳（`include/version.mk`、`include/image.mk`）在 6.18.66 树中仍生效。
5. `fw4-mlo-offload` 钩子/服务随 `custom/files` 进入镜像。
6. 构建后按既有流程：iCloud 备份 → `sysupgrade -F` → 冷启动 →
   1.7 Gbps 内网测速、PPE entries、OAF、passwall、Xray、CA 黑名单。

## 8. 风险

- **6.18.66 是较新的内核**：带来 L1 修复，也可能有新回归，需一轮 soak。
- **fanboy `ubi2` 每日 rebase**：构建必须钉 `5b5fc0b16d`（或当时的固定 sha）。
- **mt76 pin 仍是 2026-10-28**：我们的 9996/9997 等回填仍然必需。
- **compat 1.0/2.0**：预演分支已补 2.0；若上游后续修正，需要对齐。
- **移植补丁取舍**：NoTengoBattery/hurryman/YYH 的移除需要用实机行为验证，而不是只看编译。

## 9. 构建树准备（Lima，2026-12-04）

- 树：`/mnt/qnap/projects/xr1710g/fanboy-ubi2`（dryrun 快照 + 评审修订补丁）
- `dl` 软链到 `/mnt/qnap/dl`；ccache 使用 `/mnt/qnap/ccache`
- `./scripts/feeds update -a && install -a` 成功；5 个 feed 补丁应用
- `make defconfig` 成功（只有未选包 fwknopd/iptables 的递归依赖提示）
- 板级 LuCI 包都在：`luci-app-airoha-flowsense`、`luci-app-airoha-npu`、
  `luci-app-w1700k-fancontrol`、`luci-app-mlo`
- 已应用评审补丁：YYH 补丁剩 4 个（220 移除），DTS `wait-for-pcie0-perst` 已加，
  mt76 19 个补丁

**踩坑**：只跑 `make target/linux/compile` 会在 kernel 配置阶段失败
（`staging_dir/host/bin/m4` 不存在）——必须先构建 host 工具和工具链：

```sh
make -j$(nproc) tools/install
make -j$(nproc) toolchain/install
make -j$(nproc) target/linux/compile
make -j$(nproc) package/kernel/mt76/compile
make -j$(nproc) world
```

## 10. 预演产物位置

- 预演树：`/Users/bob/Other/iwrt-local/fanboy-ubi2-dryrun`（shallow clone，分支 `fanboy-ubi2`，
  33 个 overlay 提交 + compat 2.0 提交）
- overlay patch 导出：`/Users/bob/Other/iwrt-local/migration-patches/`（33 个）
- 评审修订补丁：`/Users/bob/Downloads/xr1710g-6.18.66-prebuild.patch`
  （YYH-220 移除 + PCIe DTS + hurryman-9991 零 NSS 修正；已应用到 fanboy-ubi2 分支）
- 源码快照（供评审/上传）：`/Users/bob/Other/iwrt-local/xr1710g-dryrun.tar.gz`
  （`git archive fanboy-ubi2`，18 MB，sha256 `5b541a539fc1b196…`）
- 本文档：`docs/xr1710g-fanboy-6.18.66-migration-dryrun.md`

## 11. 首轮实机验证（2026-12-04）

镜像 `immortalwrt-pbodq2-xr1710g-snapshot-20261204-061733-…`（89.5 MB）
刷入并在 `gemtek,xr1710g-ubi` 上启动：

| 项 | 结果 |
|---|---|
| 内核 | 6.18.66 |
| board / compat | `gemtek,xr1710g-ubi` / 2.0（`sysupgrade -T` 通过，无需 `-F`） |
| PCIe | 2 × MT7996（primary + secondary） |
| WAN / eth0 | 10000 Mb/s，carrier=1 |
| NPU | airoha-npu 0.8 / mt7996e NPU 0.8 |
| dmesg | SER/复位/固件崩溃/RCU stall = 0 |
| 5G | ch52 160MHz，EHT-MCS11 NSS2，2401.9/2401.9 Mbps，signal ≈ -44 dBm |

### 已修问题

- 镜像缺 `apk`：ImmortalWrt seed 关掉了两个 apk variant，fanboy 基础树因此没有
  包管理器。`custom/config.fragment` 固定 `CONFIG_PACKAGE_apk-mbedtls=y`。
- `luci-app-airoha-flowsense` / `luci-app-w1700k-fancontrol` 缺失：pbodq2 的设备块
  会强制选中，fanboy profile 不会。已 pin 进 fragment。
- 5G 吞吐异常：下载 148–389 Mbps、上传 907–1347 Mbps。采样显示下载掉速时
  station `tx bitrate` 跌到 **143.3 Mbps（约 20 MHz / 1SS）**，随后几秒内爬回
  2401.9；`token_count` 最大仅 11、TX 队列始终为 0，基本排除 txfree token 泄漏。
  带宽回退方向只在 AP→STA，怀疑 EHT rate control（`hurryman-9990`）或客户端
  主动缩小接收带宽（iPhone 低电量模式）。待对照 HE160 / EHT80。

### OpenClash 完整版（同批次重编）

- `luci-app-openclash` 0.48.002（feeds）+ 仓库内 `package/net/openclash-core`
- 内核固定 OpenClash `core` 分支 commit `261e1995…`，装为
  `/etc/openclash/core/clash_meta`（`Mihomo Meta alpha-gbc76c13`）
- 镜像 110.4 MB；`rootfs_data` 由 326 MiB 自动缩到 281 MiB，`sysupgrade` 正常

## 12. 发布（2026-12-04）

- Tag：`fanboy-ubi2-20261204-5b5fc0b1`
- Release：`ImmortalWrt for XR1710G (fanboy-ubi2 6.18.66) 20261204-5b5fc0b1`
- 镜像：`immortalwrt-pbodq2-xr1710g-snapshot-20261204-103432-…-sysupgrade.itb`
  （110.4 MB，sha256 `3d307101ee995c61…`）
- 版本串：`ImmortalWrt pbodq2 XR1710G SNAPSHOT 5b5fc0b16d 20261204 103358
  fanboy-ubi2 5b5fc0b16d`
- 构建时用 `REVISION=5b5fc0b16d BUILD_BRANCH=fanboy-ubi2
  VERSION_BUILD_COMMIT=5b5fc0b16d` 覆盖，避免快照树 `git init` 产生的
  `r0-acca58d … master acca58d0` 版本串

## 13. 5G EHT160 复测（同日稍后）

- 现象：切到 EHT160 后 ACS 报 `Failed to compute ideal channel`，`AP-DISABLED`
- 原因：`acs_exclude_dfs=1`。CN 的 160MHz 块（ch36–64、ch100–128）都含 DFS，
  5725–5850 只有 80MHz 宽；排除 DFS 后没有任何可用的 160MHz 频道
- 处理：`acs_exclude_dfs=0`；ACS 选 ch56 → 主信道 ch52，CAC 60s，`AP-ENABLED`
- 复测：EHT160 / ch52 / 160MHz / 2×2 EHT-MCS11，实测 **1717 / 1693 Mbps**
- 第 11 节记录的“AP→STA 回退到 20MHz、下载 150–390M”未再复现，
  暂归因于当时的 ACS/频道状态，继续观察

## 14. CPU 频率与 1400 MHz（2026-12-04）

- DTS turbo OPP：`1250/1300/1350/1400 MHz`；`boost=0` 时
  `cpuinfo_max_freq=1200000`，1400 不在 `scaling_available_frequencies` 里
- 镜像默认改为 `boost=1`
  （`target/linux/airoha/an7581/base-files/etc/config/cpufreq`）：
  - `sysupgrade` 保留配置 → 沿用当前值
  - 恢复出厂 / `-n` 刷机 → 仍是 1.4G
  - 注意 `cpufreq` init 脚本读的是**名为 `settings` 的 section**
    （`config_get_bool boost settings boost 0`），只写 `cpufreq.cpufreq.boost` 不生效
- `luci-app-airoha-npu` 的 Direct PLL 依赖 `/dev/mem`，本内核未开 `CONFIG_DEVMEM`，
  原实现读回 0 并显示 `CPU set to 0 MHz`。已修改：
  - 700–1400 MHz 走 cpufreq OPP + boost，不再写 PLL 寄存器
  - >1400 MHz 在没有 `/dev/mem` 时返回明确错误
  - `getStatus` 的 `pll_freq_mhz` 回退到 `scaling_cur_freq`
  - `setMaxFreq` 同时接受 `scaling_boost_frequencies`
- 实测（新 RPC 放 `/tmp` 调用）：
  `1400 → {"result":"ok","actual_mhz":1400}`；
  `1600 → only OPP frequencies (700-1400 MHz) are supported without /dev/mem`
- 代码：fanboy 分支 `fanboy-ubi2`（`f261932` + `d09c3f9`）

## 15. 上游 fanboy ubi2 重写（2026-12-06）

- fanboy `ubi2` 在 12-05 被 force-push：head `5b5fc0b16d` → `195a019f`，
  与旧历史**无共同祖先**（仓库重新初始化），旧基线已不在新历史里
- kernel 仍 6.18.66，mt76 仍 2026-10-28；XR1710G 相关净差异只有 4 处：
  - 删除 mt76 `0008-wifi-mt76-mt7996-offload-5GHz-via-WDMA0.patch`
  - 新增 `0219-wifi-mt76-mix-NPU-flow-hash-for-RPS.patch`
  - 新增 packet steering：`99-packet-steering`（默认 `packet_steering=2`）+
    netifd `60-packet-steering` hotplug（VAP 重建后补 RPS mask）
  - 刷新 ASoC mediatek reg 补丁
- 已应用到 `fanboy-ubi2` 分支（`a27d358`）与构建树，`git apply --check` 干净
- 后续 rebase/同步以 `195a019f` 为基；`5b5fc0b16d` 只作为旧构建记录保留

## 16. fanboy-ubi2-next 跟进版（2026-12-11）

- 上游：`OpenWRT-fanboy/OpenW1700k` `ubi2` @ `818b7e22`（kernel 6.18.66，
  mt76 `2026-12-09` `d51a5f8f`）
- overlay：`kaiwater/OpenWRT-W1700K-XR1710G` `fanboy-ubi2-next` @ `189f4ea4`
  （旧历史是 squash 的，不能直接 rebase；取 `5b5fc0b1`→overlay 的 diff
  重新打到 `818b7e22`）
- 删除已进上游的 mt76 回填：`129`、`9994`、`9995`、`9996`、`9997`
- NoTengoBattery NPU RX 所有权补丁只保留 refill 半边；dequeue 半边已被
  `mt76_npu_rx_process_entry` 取代
- `usteer` 因新 libpcap 的 `warn_unused_result` 与自带 `-Werror` 编不过，
  加 `-Wno-error=unused-result` feed 补丁
- OpenClash 完整版（`openclash-core`，mihomo 2026.10.12）+ geo 两件套；
  恢复 `apk-mbedtls`，`hostapd-utils` 进 DEVICE_PACKAGES，带
  `fping`/`mtr-nojson`/`nload`
- LuCI NPU 页面把 `scaling_boost_frequencies` 合并进 `cpu_avail_freqs`，
  1.25–1.4 GHz 可选（此前列表只到 1.2G）
- 镜像：`20261211-130118`，sha256 `4ba47a5de31e98d231b1b333ff9451ec6111e509ef93c46aeb3345fb0889d52e`
- 实机：kernel 6.18.66 / mt76 2026.12.09 / compat 2.0；OpenClash core 运行；
  WAN 10G；5G EHT160；CPU 4 核 1.4 GHz
