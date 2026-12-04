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

### 3.2 fanboy 自带、替代 pbodq2 的 mt76 补丁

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

> pbodq2 基线里的 `NoTengoBattery` 握手补丁和 `hurryman-9990/9991/9992`
> **不再带入**（fanboy 的 0005/0006/0007/0008 是同一方向的新版本）；
> 需要在构建后确认 rx 负载与 6 GHz 行为没有回退。

### 3.3 需要单独确认的板级内核补丁

pbodq2 基线（Morgan 的 20 个提交）里这些补丁在 fanboy 6.18.66 **不存在**：

```
YYH-203 pinctrl: fix pcie reset pins
YYH-204 pinctrl: mux requested AN7581 pins as GPIO
YYH-220-11 phy: initialize USB2 SerDes for PCIe
YYH-914  PCI: mediatek-gen3: configure EN7581 link before PERST
YYH-914b PCI: mediatek-gen3: coordinate EN7581 dual-HIF PERST
```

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

## 5. 构建前检查清单

1. YYH/PCIe/PHY 补丁是否需要回填（见 §3.3）。
2. `make defconfig` 后检查 `.config` 差异：被移除的符号、新增的默认包。
3. feeds 安装后确认 passwall / xray / xray-plugin / smartdns-ui / OAF / lucky 均可用。
4. 版本串与文件名时间戳（`include/version.mk`、`include/image.mk`）在 6.18.66 树中仍生效。
5. `fw4-mlo-offload` 钩子/服务随 `custom/files` 进入镜像。
6. 构建后按既有流程：iCloud 备份 → `sysupgrade -F` → 冷启动 →
   1.7 Gbps 内网测速、PPE entries、OAF、passwall、Xray、CA 黑名单。

## 6. 风险

- **6.18.66 是较新的内核**：带来 L1 修复，也可能有新回归，需一轮 soak。
- **fanboy `ubi2` 每日 rebase**：构建必须钉 `5b5fc0b16d`（或当时的固定 sha）。
- **mt76 pin 仍是 2026-10-28**：我们的 9996/9997 等回填仍然必需。
- **compat 1.0/2.0**：预演分支已补 2.0；若上游后续修正，需要对齐。
- **移植补丁取舍**：NoTengoBattery/hurryman/YYH 的移除需要用实机行为验证，而不是只看编译。

## 7. 预演产物位置

- 预演树：`/Users/bob/Other/iwrt-local/fanboy66-dryrun`（shallow clone，分支 `dryrun`，
  33 个 overlay 提交 + compat 2.0 提交）
- overlay patch 导出：`/Users/bob/Other/iwrt-local/migration-patches/`（33 个）
- 本文档：`docs/xr1710g-fanboy-6.18.66-migration-dryrun.md`
