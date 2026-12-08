# XR1710G：5 GHz 160 MHz 与 DFS/CAC 调查

日期：2026-12-01
设备：Gemtek / Brightspeed XR1710G（`gemtek,xr1710g-ubi`），MT7996
固件：pbodq2 `r0+27-b8a243f146`，kernel 6.18.60，mt76 `0936617d`

## 1. 结论摘要

- 在 `country CN` 下，5 GHz 的 **160 MHz 必然跨入 DFS 信道（ch52–64）**，
  hostapd 每次启动/重启该 radio 都必须做 **60 秒 CAC**；期间 5G 不发射 beacon，
  SSID 不可见。
- `wifi reload`（配置热重载）还可能让 AP 停在 `DFS-PRE-CAC-EXPIRED` 后
  **不再启动 CAC**，表现为 AP 一直 `DOWN/NO-CARRIER`；此时需要
  `wifi down; wifi up`（或重启）才能恢复。
- 若不需要 160 MHz 峰值，改用 **80 MHz** 可以完全避开 DFS/CAC：
  - ch36/ch48 的 80 MHz 块为 5170–5250 MHz，非 DFS；
  - ch149 的 80 MHz（5725–5850 MHz）也非 DFS，且 CN 允许更高功率。
- 如果保留 160 MHz，只能接受“每次 radio 重启约 60 秒空窗”，并避免在
  使用时段做无线配置变更。

## 2. 监管与信道事实

```text
$ iw reg get
country CN: DFS-FCC
  (2400 - 2483 @ 40), (N/A, 20)
  (5150 - 5250 @ 80), (N/A, 23), NO-OUTDOOR, AUTO-BW
  (5250 - 5350 @ 80), (N/A, 20), (0 ms), DFS, AUTO-BW
  (5725 - 5850 @ 80), (N/A, 33)
```

- 非 DFS 的 5 GHz 连续带宽只有 **5150–5250（80 MHz）** 和 **5725–5850（125 MHz）**。
- 160 MHz 需要 5170–5330（以 ch36/ch48 为中心），必然包含 5250–5330（ch52–64，DFS）
  → 必须 CAC。
- 配置（当时）：

```text
wireless.radio1.band='5g'
wireless.radio1.channel='48'
wireless.radio1.htmode='EHT160'
hostapd: channel=48, vht/he/eht_oper_chwidth=2 (160 MHz), seg0=50
```

## 3. 观测到的行为

### 3.1 正常重启：60 秒 CAC

```text
12:59:43 phy0.1-ap0: DFS-CAC-START freq=5240 chan=48 width=2 seg0=50 cac_time=60s
13:00:43 phy0.1-ap0: DFS-CAC-COMPLETED success=1 ... radar_detected=0
13:00:44 phy0.1-ap0: AP-ENABLED
```

CAC 期间 `phy0.1-ap0` 为 `DOWN/NO-CARRIER`，5G SSID 不可见；客户端会落到
2.4G 或蜂窝。历史上多次 reload 都伴随 60 秒 CAC（11-25、11-26、11-27 均有记录）。

### 3.2 `wifi reload` 卡死：PRE-CAC 过期但不重新 CAC

关 BSS Load 后执行 `wifi reload`（2026-11-30 12:57）：

```text
12:57:11 phy0.1-ap0: HT_SCAN->DISABLED
12:57:12 phy0.1-ap0: AP-DISABLED
12:57:12 phy0.1-ap0: DFS-PRE-CAC-EXPIRED freq=5260 ... 5280 ... 5300 ... 5320
（之后没有 CAC-START / CAC-COMPLETED / AP-ENABLED）
```

AP 保持 `DOWN` 超过 2 分钟；随后 `wifi down; wifi up` 才重新走 CAC 并恢复。
推测是 hostapd 在 reload 路径上让 160 MHz 扩展信道的 background/pre-CAC 失效，
但没有重新发起完整 CAC。

### 3.3 恢复后的链路质量

```text
iPhone（Wi-Fi 7）：tx 2401.9 / rx 2401.9 Mbps，160MHz EHT-MCS11 NSS2
MacBook（Wi-Fi 6）：tx 864.8 / rx 1200.9 Mbps，80MHz HE-MCS8/11 NSS2
```

说明 160 MHz 工作时链路本身正常；问题只在 CAC 窗口和 reload 卡死。

## 4. 方案对比

| 方案 | DFS/CAC | 峰值（2SS） | 说明 |
|---|---|---|---|
| ch36/48 + 160 MHz | 需要，60 s CAC | 2402 Mbps PHY，实测约 1.7 Gbps | 当前配置；每次重启有 60 s 空窗；reload 可能卡死 |
| ch36/48 + 80 MHz | 不需要 | 1201 Mbps PHY，预计 0.8–0.9 Gbps | 最稳；不跨 DFS |
| ch149 + 80 MHz | 不需要 | 1201 Mbps PHY | CN 允许 33 dBm，覆盖更好；5.8G 干扰/设备支持需实测 |
| 6 GHz | 不需要 | 更高 | `country CN` 下 6 GHz 未开放，不可用 |

## 5. 建议

1. **稳定性优先**：将 5G 改为 `htmode=EHT80`，channel 固定在 36/48（或试 149），
   可彻底消除 CAC 空窗。代价是峰值减半左右。
2. **保留 160 MHz**：
   - 接受每次 radio 重启约 60 秒 5G 空窗；
   - 不要在有人使用时做无线配置变更；
   - 变更后若发现 `phy0.1-ap0` 一直 `DOWN` 且日志出现 `DFS-PRE-CAC-EXPIRED`，
     执行 `wifi down; wifi up`（不要只 `wifi reload`）；
   - 可配合 Graylog 监控 `DFS-CAC-START/COMPLETED` 与 `AP-ENABLED`。
3. **不要在同一 radio 上同时折腾 MLO**：MLD + 160 MHz 会叠加 MLD reload 缺陷
   （见 `docs/xr1710g-mlo-disappearance-report.md`）。
4. 任何“测速偏低”先确认不在 CAC 窗口内，再看 station 协商速率。

## 6. reload vs 冷启动：带宽差异验证（2026-12-01）

现场有一种说法：**reload 后 5G 能用但只到 80 MHz，冷重启后才恢复 160 MHz**。
判据应当是 **AP 的工作带宽**（`iw dev phy0.1-ap0 info` 的 `width`），
而不是 `station dump` 里的 `tx/rx bitrate`——后者只代表某个客户端当时协商到的带宽。

实测与日志：

| 场景 | `iw dev phy0.1-ap0 info` | 说明 |
|---|---|---|
| 冷启动后（uptime 23 min） | `channel 48, width 160 MHz` | 160 MHz |
| 配置未变的 `wifi reload` | `channel 48, width 160 MHz` | 无 CAC（配置无变化），仍 160 MHz |
| Graylog 07:16–07:52Z（15:16–15:52 CST） | 所有 `DFS-CAC-COMPLETED` 均为 `chan_width=5` | 5 = 160 MHz |
| 15:43 那次无 CAC 的 `AP-ENABLED` | 对应手动 `149/EHT80` | 非 DFS，立即启用 |

同窗口的 `DFS-CAC-START` 均为 `width=2`（hostapd 的 160 MHz 枚举），
`DFS-CAC-COMPLETED` 为 `chan_width=5`，且没有 `DFS-RADAR-DETECTED`。

结论（就现有证据）：

- **不支持“AP 在 reload 后自动降到 80 MHz”**；成功 CAC 的场景 AP 都是 160 MHz。
- 80 MHz 的读数更可能来自**客户端协商**（例如 HE 80 MHz 的 MacBook），
  或来自 `AP-DISABLED` 的启动失败窗口（此时 `iw` 根本没有可用带宽）。
- 没有雷达命中记录，因此也不能归因于雷达触发的 30 分钟 NOP。

若要彻底坐实，需要一次“**改一个 5G BSS 参数触发 reload**”的测试，
同时记录 `iw dev phy0.1-ap0 info` 的 `width` 与 `station dump` 的速率；
仅改无关键（如 `bss_load_update_period`）可能不会触发 radio 重启。

## 7. 复现/取证命令

```sh
# 监管与信道
iw reg get
iw phy phy0 info | sed -n '/Band 2/,+6p'
iw dev phy0.1-ap0 info

# CAC 与 AP 状态
logread | grep -iE 'DFS-CAC|PRE-CAC|AP-ENABLED|AP-DISABLED'

# Graylog（source:XR1710G）
#   message:"DFS-CAC" / message:"DFS-PRE-CAC-EXPIRED"
#   message:"AP-ENABLED" / message:"AP-DISABLED"

# 客户端协商速率
iw dev phy0.1-ap0 station dump | grep -E 'tx bitrate|rx bitrate|signal'
```

> 复现 CAC 只需触发一次 5G radio 重启（例如改一个 BSS 参数后 `wifi reload`），
> 但会造成约 60 秒 5G 中断，请在空闲时进行。
