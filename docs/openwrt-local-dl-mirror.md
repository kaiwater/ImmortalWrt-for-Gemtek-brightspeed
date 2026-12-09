# 本地 OpenWrt dl 缓存（内网）

构建时 `dl/` 里的源码 tarball 会优先从一台内网 NAS 的缓存获取，避免重复从
GitHub / kernel.org 下载。这份缓存是**手工维护**的，本文件记录它的位置、
使用方法，以及把新构建的 tarball 放回去的步骤。

> 这是内网地址，只用于构建环境；不要写进 release notes 或公开文档。

## 位置

| 用途 | 位置 |
|---|---|
| NAS 目录（Mac 挂载） | `/Volumes/Web/Openwrt_Package_Downloads` |
| HTTP（构建机访问） | `http://192.168.2.141/Openwrt_Package_Downloads/` |
| 索引 | 同目录 `index.html`、`_manifest.tsv` |

- 规模：约 4.6 GiB / 428 个文件（2026-12-09 时点）
- `_manifest.tsv`：每行 `文件名<TAB>大小<TAB>sha256<TAB>来源`
- `_conflicts/<source>/`：不同构建机的同名不同 hash 版本
- 来源列是构建机名：`main`、`qnap`、`cs02`、`cs02b`、`rax`、`be12` …

## 构建如何使用

`1710-ubi.config` 已经设置：

```
CONFIG_LOCALMIRROR="http://192.168.2.141/Openwrt_Package_Downloads"
```

`scripts/download.pl` 会先尝试 `CONFIG_LOCALMIRROR`，再走上游/项目镜像。
也支持另外两种方式：

- `scripts/localmirrors`：每行一个 URL
- `DOWNLOAD_MIRROR` 环境变量：分号分隔多个 URL

如果某棵构建树的 `.config` 里这一项还是空的：

```sh
sed -i 's|^CONFIG_LOCALMIRROR=.*|CONFIG_LOCALMIRROR="http://192.168.2.141/Openwrt_Package_Downloads"|' .config
make defconfig
```

验证本地镜像是否命中（不会触发构建）：

```sh
MKHASH=$PWD/staging_dir/host/bin/mkhash TOPDIR=$PWD \
  perl scripts/download.pl /tmp/dltest <file> <sha256> <file> http://invalid.example/
```

看到 `+ curl http://192.168.2.141/...` 且文件校验通过，就说明先走了本地镜像。

## 把新构建的 tarball 放回缓存

1. 在构建机（Lima `qnap-test`）上找新文件：

```sh
find /mnt/qnap/dl -maxdepth 1 -type f -newermt "2026-12-09 00:00" \
  -printf "%f\t%s\n" | sort
```

2. 打包并拷到宿主：

```sh
cd /mnt/qnap/dl
tar cf /tmp/newdl.tar <files...>
```

```sh
limactl copy qnap-test:/tmp/newdl.tar /tmp/newdl.tar
```

3. 解包到镜像目录：

```sh
cd /Volumes/Web/Openwrt_Package_Downloads && tar xf /tmp/newdl.tar
```

4. 更新 `_manifest.tsv`：追加 `文件名<TAB>大小<TAB>sha256<TAB>来源`，
   来源用构建机名（例如 `qnap`）。同名文件先查 `_conflicts/`，不要直接覆盖。

5. 重新生成索引：

```sh
python3 scripts/gen-dl-index.py /Volumes/Web/Openwrt_Package_Downloads
```

6. 验证 HTTP 页面和文件：

```sh
curl -s http://192.168.2.141/Openwrt_Package_Downloads/ | grep <file>
curl -sI http://192.168.2.141/Openwrt_Package_Downloads/<file>
```

## 注意

- Lima VM 看不到 `/Volumes/Web`，只能走 HTTP，或先 `limactl copy` 到宿主再写。
- 不要删除别人放的文件；同名不同 hash 放进 `_conflicts/<source>/`。
- 大文件也值得放（`linux-firmware-*.tar.xz` 单个 600 MB+），一次缓存能省很多时间。
- 索引不是自动更新的：新增文件后必须更新 `_manifest.tsv` 并运行
  `scripts/gen-dl-index.py`。
- 这个缓存只覆盖 `dl/` 源码 tarball，不包含 feeds 的 git 仓库。
