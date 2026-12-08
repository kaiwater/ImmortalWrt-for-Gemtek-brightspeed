# XR1710G MLO SSID 消失故障报告（2026-11-26 ～ 11-30）

## 1. 摘要

- **现象**：5 GHz 的 MLO SSID（下称 `<MLO-SSID>`）在多台设备（iPhone / MacBook）上突然搜不到，
  接口仍在、系统无重启；此后一直不可见，直到手动删除该 SSID。
- **结论**：**不是 Wi-Fi jammer，也不是 DFS**。两次独立原因：
  1. **11-26**：MLD 组里包含 6 GHz 链路（radio2 / ch37 / 6135 MHz），而 `country CN` 下 6 GHz
     信道全部禁用 → hostapd `AP-DISABLED`，整个 MLD 起不来；
  2. **11-28**：一次由 `ignore_broadcast_ssid` 变更触发的 reload 把 MLD 拆掉后**没有重新创建**
     → `<MLO-SSID>` 消失且 `wifi reload` 不自愈，直到 11-30 手动删除。
- 另有两个相关但独立的问题：DFS CAC 导致**重启后约 60 秒空窗**；`nf_conntrack` 表满导致丢包。

## 2. 环境

| 项 | 值 |
|---|---|
| 设备 | Gemtek / Brightspeed XR1710G（`gemtek,xr1710g-ubi`） |
| 固件 | ImmortalWrt pbodq2 `r0+27-b8a243f146`（20261125） |
| 内核 / mt76 | 6.18.60 / `0936617d`（2026-10-28） |
| 无线 | MT7996；2.4G + 5G（ch36→ch48，160MHz）；6 GHz 在 CN 下禁用 |
| 日志 | Graylog 6.2.0（source `XR1710G`）+ 本地 `logread`（仅约 12 小时） |

> 本文中的 SSID、MAC、内网地址均已脱敏。Graylog token 不入库。

## 3. 时间线（CST）

| 时间 | 事件 |
|---|---|
| 11-24 20:32 | 客户端 `<mac-A>` 在 `<MLO-SSID>` 上 `excessive missing ACKs`（14 天内仅 2 次之一） |
| 11-26 12:11 | iPhone 仍能连上 `<MLO-SSID>`（4-way handshake 完成） |
| 11-26 12:16 | MacBook `<mac-A>` 因 `excessive missing ACKs` 掉线 |
| 11-26 12:20 | wifi reload；hostapd 尝试在 6 GHz（phy0.2）创建 MLD → channel 37 不支持 → `AP-DISABLED` |
| 11-26 12:31–12:32 | 修复（MLO 只保留 5 GHz）后整机 wifi 重启：`DFS-CAC-START` → 60s 后 `CAC-COMPLETED`，`ap-mld0` link up |
| 11-28 18:39:28 | reload #1：`Remove MLD` → `AP-DISABLED` → `Create MLD` → 18:39:30 link up（正常恢复） |
| 11-28 18:42:52 | reload #2：**`bss phy0.1-ap0 changed in ignore_broadcast_ssid, replacing it`** → 只 `Set MLD config` / `Start pending MLD interfaces`，**没有 Create MLD**，`ap-mld0` 从此消失 |
| 11-28 ～ 11-30 | 客户端改连普通 5G BSS；`ap-mld0` 无任何日志 |
| 11-30 12:11:45 | 手动删除 `<MLO-SSID>`：`Remove bss 'ap-mld0'` / `Skip MLD interface` |
| 11-30 12:12:26 | 普通 5G BSS reload，SSID 名改为 `<MLO-SSID>`（作为普通 AP 使用） |

## 4. 关键日志证据

### 4.1 11-26：6 GHz 链路不可用导致 MLD 起不来

```text
hostapd: <MLO-SSID>: Configured channel (37) or frequency (6135) ... not found from the
         channel list of the current mode (2) IEEE 802.11a
hostapd: <MLO-SSID>: Hardware does not support configured channel
hostapd: Could not select hw_mode and channel. (-3)
hostapd: <MLO-SSID>: AP-DISABLED
hostapd: hostapd.add_iface failed for phy phy0.2 ifname=<MLO-SSID>
```

`iw reg get`：`country CN: DFS-FCC`，仅 2.4G / 5.15–5.35 / 5.725–5.85，无 6 GHz；
`iw phy phy0 info` 中 6 GHz 信道全部 `(disabled)`。

### 4.2 11-28：reload 后 MLD 没有重建（本次“突然消失”的直接原因）

```text
# reload #1（正常）
hostapd: Remove MLD interface <MLO-SSID>
hostapd: <MLO-SSID>: AP-DISABLED
hostapd: Create MLD interface <MLO-SSID> on phy phy0, radio mask: 2
kernel: br-lan: port 5(<MLO-SSID>) entered forwarding state
netifd: Network device '<MLO-SSID>' link is up

# reload #2（致命）
hostapd: bss phy0.1-ap0 changed in ignore_broadcast_ssid, replacing it
hostapd: Set MLD config: [ "<MLO-SSID>" ]
wpa_supplicant: Start pending MLD interfaces
netifd: wifi-scripts: Preparing interface: <MLO-SSID>
# 之后：没有 Create MLD、没有 netdev 注册、没有 AP-ENABLED
```

此后 11-28 18:42 ～ 11-30 12:11，Graylog 中 `ap-mld0` 相关消息为 0 条；期间客户端都连到
`phy0.1-ap0`（普通 5G）并正常握手 → 说明射频正常，只有 MLD 丢失。

### 4.3 DFS CAC：重启后的 60 秒空窗（不是最初消失的原因）

```text
phy0.1-ap0: DFS-CAC-START freq=5180 chan=36 sec_chan=1, width=2, seg0=50, seg1=0, cac_time=60s
phy0.1-ap0: DFS-CAC-COMPLETED success=1 ... radar_detected=0
<MLO-SSID>: link is up
phy0.1-ap0: AP-ENABLED
```

5 GHz 使用 ch36/ch48 + 160MHz 时会跨入 ch52–64（DFS），因此**每次 radio 重启都要 CAC 60 秒**，
期间 5 GHz/MLD 不发 beacon。该窗口内查询 DFS/CAC 之外没有任何异常。

### 4.4 排除项

| 假设 | 结论 | 依据 |
|---|---|---|
| Wi-Fi jammer / deauth 洪水 | 无数据支持 | 14 天内 `excessive missing ACKs` 仅 2 条；`authentication failed` 0；无 deauth 洪泛 |
| 驱动 hard lock（PS-sync TLV / RCU stall） | 不适用 | `dmesg` 无 RCU stall；我们的 mt76 pin 已含 `tag_len < sizeof(*tlv)` 修复（mt76#1109） |
| DFS / radar | 11-28 18:38–18:44 窗口 0 条 DFS/CAC | Graylog 窗口查询 |
| 6 GHz 信道 | 11-28 窗口无 `Could not select hw_mode` | 该窗口查询为 0 |

## 5. 相关上游问题

- `openwrt/openwrt#25549`：**mt7996: beacons occasionally sent with an all-zero body for ~6 s**
  （open，2026-10-03；怀疑固件；与 BSS Load beacon 更新周期相关）——可能造成“接口在、SSID 短暂不可见”。
- `openwrt/mt76#1109`：zero-length PS-sync TLV causes RCU stall（MLO AP；**我们的 pin 已包含修复**）。
- hostap 邮件列表：**mt7996 AP stops beaconing after channel switch with 6.17+**（切信道后的 beacon 停止）。
- 本次 11-28 的现象更像 **hostapd/wifi-scripts 的 MLD reload 缺陷**：配置变更触发 reload 时 MLD 被移除但未重建。

## 6. 独立问题：conntrack 表满

```text
nf_conntrack_count=58963  nf_conntrack_max=65536
kernel: nf_conntrack: table full, dropping packet
```

与 MLO 无关，但会丢包；建议调大 `nf_conntrack_max` 或缩短 UDP timeout。

## 7. 缓解与建议

1. **MLO 保持关闭**（已完成）：当前 5 GHz 为普通 AP，稳定性优先。
2. 若以后重新启用 MLO：
   - 任何 5G BSS 配置变更后执行 `wifi down; wifi up`（或重启），不要只 `wifi reload`；
   - 验证 `ip -br link show ap-mld0` 为 UP、`iw dev ap-mld0 info` 有 ssid/channel；
   - 避免在 MLD 存在时修改 `ignore_broadcast_ssid` / hidden 等 BSS 参数。
3. **试验关闭 BSS Load 更新**（对应 #25549 的触发点）：在 5G BSS 上设置
   `bss_load_update_period=0`（OpenWrt 若未映射该 UCI，需要写入 hostapd 配置或补 wifi-scripts）。
4. **5G 降到 80MHz**：避免 ch52–64 DFS，消除重启后的 60 秒空窗。
5. **调大 conntrack 表**，并观察是否仍有 `table full`。
6. 可把 4.2 的日志整理成 hostapd/wifi-scripts 上游 issue。

## 8. 后续观察（2026-11-30）

- 12:57 关闭 BSS Load（8 个 BSS `bss_load_update_period=0`）后执行 reload，5G 因
  ch48/160MHz 进入 CAC，**12:57–13:00:43 不可用**；期间一次测速得到 391/452 Mbps，
  属于空窗/刚重连的瞬态，不代表稳态。
- 13:14 / 14:55 客户端重连 5G：iPhone 协商 **2401.9 / 2401.9 Mbps，160MHz
  EHT-MCS11 NSS2**；自建 Speedtest（内网 NAS）恢复正常。
- 结论：无线链路正常；继续观察关闭 BSS Load 后是否还会出现 #25549 的 beacon 异常，
  以及长期是否再出现 MLD/SSID 消失。

## 9. 附录：取证方法

- Graylog：`http://<graylog>:9000`，source 字段 `XR1710G`；
  查询示例（需 token，token 不入库）：
  ```
  GET /api/search/universal/relative?query=message:"ap-mld0"&range=1209600&limit=100&fields=timestamp,message
  Accept: application/json
  Authorization: Basic <token>:token
  ```
- 本地 `logread` 只保留约 12 小时，排查跨天问题必须用 Graylog。
- 设备 syslog 已指向 `<graylog-host>`（`/etc/config/system` 的 `log_ip`）。
