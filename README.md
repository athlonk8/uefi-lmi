# uefi-lmi

Redmi K30 Pro（`lmi`，SM8250）的 Mu-Silicium 板级 overlay，按 UniXNU 的
[UEFI 固件文档](https://unixnu.com/zh/porting/uefi-firmware) 在 GitHub Actions 上构建，
产物是可以用 `fastboot boot` **临时启动**（不刷入任何分区）的启动镜像。

## 仓库内容

| 路径 | 用途 |
| --- | --- |
| `Platforms/Xiaomi/lmiPkg/lmi.dsc`、`lmi.fdf` | EDK II 板级描述；UniXNU 的四个模块排在 `BdsDxe` 之前 |
| `Platforms/Xiaomi/lmiPkg/Include/` | `APRIORI.inc`、`DXE.inc`、`RAW.inc` 组件清单 |
| `Platforms/Xiaomi/lmiPkg/Library/` | 板级内存映射与配置文件映射 |
| `BootShim/BootShim.S` | 把固件卷搬到加载地址的 shim |
| `Resources/Configs/lmi.toml` | 固件基址/大小与 Android boot image header 参数 |
| `Binaries-lmi.zip` | 从本机 XBL 提取的厂商 DXE 集，见 [`docs/firmware-inputs.md`](docs/firmware-inputs.md) |
| `DeviceTree/lmi.dtb` | 手机的编译后设备树，打包时追加到 kernel 字段 |
| `patches/entry-arg-hob.patch` | 恢复 SEC 的入口参数 HOB 交接，见下节 |
| `scripts/adapt.py` | 启动镜像的校验适配，见下节 |
| `.github/workflows/build-uefi.yml` | 云编译流程 |

## 云编译

仓库 **Actions → build-uefi → Run workflow**。可改的参数：

| 输入 | 默认值 |
| --- | --- |
| `unixnu_repo` / `unixnu_ref` | `yang232138/UniXNU` / `main` |
| `device_repo` / `device_ref` | `yang232138/lmipro` / `main` |
| `mu_commit` | `e51cd877e31c8fbb322032dc4cb6715e83d25ad3` |
| `unique_chip_id` | `0x8011`（占位值，见下） |
| `skip_userdata` | `false` |
| `macos_runner` | `macos-26`（arm64 池） |
| `alternate_runner` | 空（不换池；原因见下） |
| `retry_limit` / `retry_count` / `primary_runner` | `8` / `0` / 空 |

作业：

- **firmware**（`ubuntu-latest`）：按文档构建固件卷并打一个裸 `boot.img`。
- **userdata**（macOS，`skip_userdata=false` 时）：`./unixnu build userdata` 生成根镜像 `userdata-root.img`，另出 Data 种子；artifact 名为 `lmi-userdata-root` 和 `lmi-data-seed`。
- **payload**（macOS）：XNU 内核步骤由 Xcode 驱动，所以在 Apple runner 上构建内核和 payload（FAT 卷 ramdisk），再打包成带启动项的 `boot.img`，artifact 名为 `lmi-boot-payload`。
- **retry**（`ubuntu-latest`）：见下。

`unique_chip_id` 是 payload 的平台种子，`board.toml` 把它标为 `required`。默认值是占位值：它能验证构建链，但平台身份不是真机的，**不保证能启动到系统**。拿到真实种子后通过该输入或 secret 传入。

### macOS runner 与自动重试

GitHub 在 arm64 macOS 池紧张时，会把 15 分钟内没被 runner 接走的作业直接取消（注释是
“The job was not acquired by Runner of type hosted”）。这种取消的作业一步都没跑，不花时间。
`retry` 作业就是为它准备的：只要有一个 macOS 作业是这样被取消的，而且没有别的作业是
跑了之后失败的，它就用同样的参数再触发一次工作流，最多 `retry_limit` 次。**手动取消**
的 run 不会走到这一步，因为它剩下的作业会一起被取消。

两个 macOS 作业的 runner 由 `macos_runner` 决定；设了 `alternate_runner` 时，重试链在
`macos_runner` 和 `alternate_runner` 两个池之间轮流。`retry_count` 和 `primary_runner` 由
`retry` 作业自己传递，手动触发时不要改。

`macos-26-intel`（x64 池）**目前不能用来构建 payload**，所以 `alternate_runner` 默认留空。
两个镜像带的是同一个 Xcode 26.6，但 Homebrew 不为 Intel 版 macOS 26 提供 bottle：`llvm`、
`lld`、`mtools` 的标签只有 arm64 和 Linux，`dtc`、`unifdef` 的 Intel 标签只到 sonoma。于是
“Install the host tools”一步在 x64 runner 上要从源码编译 LLVM：同一条 `brew install` 在
arm64 镜像上 47 秒（run 48681815929），在 x64 上两个多小时后仍未结束（run 48683921385）。

### 当前限制

- UniXNU 目前只有 `ipados-17.7.11-21H461` 一个 OS profile；iOS 26 的内核、kext ABI 与 kits 都不在支持范围内。
- 内核步骤要下载约 7 GB 的 iPadOS 恢复镜像并提取 kernelcache。
- payload 携带来自 Apple 恢复镜像的内核材料，所以 artifact 只保留 3 天；需要更严格的私密性请改用私有仓库。

流程按文档执行：固定 commit 取 Mu-Silicium、`./unixnu defconfig`、`./unixnu fetch`、
`./unixnu build firmware --uefi`，再 `./unixnu bootimg` 打包。产物 artifact `lmi-uefi`：

- `SILICIUM_UEFI.fd`：固件卷，由 `unixnu build firmware` 校验大小
- `boot.img`：shim + 固件卷，gzip 后追加设备树
- `boot.json`：header、地址与各段哈希
- `firmware.log`：EDK II 构建日志

## 临时启动

```sh
fastboot devices            # 必须能看到设备
fastboot boot boot.img      # 临时启动，不写入 boot 分区
```

开机后如果停在加载器阶段，按
[绿条诊断](https://unixnu.com/zh/guide/debugging#green-bar) 查 `boot.json` 与串口日志。

## 上游适配

### `patches/entry-arg-hob.patch`（固件，关键）

Project-Silicium v4.0 的 SEC 入口 `AArch64/ModuleEntryPoint.S` 在进入 C 代码前就把 `x0`
覆盖成栈地址，于是 bootloader 传入的设备树指针丢失，`DAEE82E6-…` 入口参数 HOB 从来不会
生成。`UniXNURamDiskDxe` 等的正是这个 HOB，所以**负载卷永远不会被发布**，菜单会出现
但没有 `xnu` 项。

补丁把 `x0` 存进 `gSecEntryArg0`，并在 `PlatformPeim` 之后构造该 HOB —— 与
[`UniXNU/uefi-sheng`](https://github.com/UniXNU/uefi-sheng) 的 sheng 分支做法一致。

### `scripts/adapt.py`（启动镜像）

`unixnu bootimg` 要求 ARM64 header 的 `image_size` 等于 `shim + 固件卷`。lmi 的 ABL 拒绝
这种镜像（Load Error），所以 `BootShim.S` 写的是裸卷大小；脚本放宽该校验，运行前会断言
上游未被改动。

### payload 窗口（`Resources/Configs/lmi.toml` 的 `[payload_window]`）

这台手机的 bootloader 忽略 boot image 的 ramdisk 字段，所以 payload（装着内核的 FAT 卷）放在
kernel 字段里，由 `BootShim`（以 `-DPAYLOAD_BASE` 编译）在固件启动前拷进一个固件为它保留的
DRAM 窗口，再由 `UniXNURamDiskDxe` 把这个窗口发布成块设备。窗口的基址和大小只写在
`lmi.toml` 的 `[payload_window]`：192 MiB，基址 `0xB2000000`，在显示转储区
（`0xB0400000` + 16 MiB）之上、4 GiB 之下。内存表里没有别的条目落在那里，
`DeviceTree/lmi.dtb` 的 `/reserved-memory` 里也没有保留区。

改这两个值时三处必须一致，`scripts/adapt.py` 在每个作业开头核对，不一致就直接失败：

1. `BootShim` 的 `PAYLOAD_BASE`（`scripts/pack_bootimg.py` 从 `lmi.toml` 读）；
2. `UniXNURamDiskDxe` 的窗口基址与块数（`scripts/adapt.py` 写入）；
3. 固件内存表的 `Payload Ramdisk` 条目（`Platforms/Xiaomi/lmiPkg/Library/MemoryMapLib/MemoryMapLib.c`）。

`pack_bootimg.py` 拒绝放不进窗口的 payload；FAT 卷的大小是设备仓库 `board.toml` 的
`[payload] size_mib`。窗口原来在 `0x93200000`，工作流 `build-uefi.yml` 原来以
`--payload-base 0x93200000` 调用打包脚本：这个参数已经从工作流里去掉，脚本对仍在传它的
调用方也只打印一行提示（参数不起作用），以 `lmi.toml` 为准。

### `BootShim/BootShim.S` 的拷贝方向

bootloader 把 kernel 字段（shim + 固件卷 + payload）解压到哪里，shim 不知道。原来的
shim 一律正向拷贝；如果镜像被加载成横跨窗口起点，正向拷贝会读到已经写坏的源数据，
payload 就是坏的。上游的 86 MiB 窗口在 `0x93200000`，从来没有碰上这种情况；192 MiB
的 payload 和新位置让这种情况变得可能。

现在的 `CopyBlock` 在“目的地址落在源区间内部”时从末尾往前拷，其余情况仍正向；payload
先拷，窗口盖住固件卷的源时则固件卷先拷。`BootShim` 的其余行为不变：无 `XNUP` 标签时
只搬固件卷，`x1` 已等于 `FD_BASE` 时什么都不拷。

这段代码在这台 Mac 上原生执行过（开发机上的测试，不在仓库里）：板上地址和尺寸、
不带 payload 的编译、另一组地址和尺寸，共 59 个用例全过；同样的测试跑上游原来的
shim，16 个横跨用例失败。真机上还没有跑过。

## 改动前须知

- 固件基址/大小（`0x9FC00000` / `0x300000`）是历史 lmi 值，编译进 BootShim 并由
  `unixnu bootimg` 复核；换机或换分区布局前先确认。
- `lmi.dsc` / `lmi.fdf` 里的四个模块顺序不要动，`UniXNURamDiskDxe` 必须在读取负载配置前就绪。
- payload 窗口（`0xB2000000` / 192 MiB）是这套固件自己选的值，不是在手机上量出来的：
  它的依据是内存表和设备树的保留区，第一次用它打包的镜像能不能启动就是它的检验。
- 文件头保持上游 BSD-2-Clause-Patent 声明。
