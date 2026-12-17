# Antigravity-ZH

让 macOS 版 [Google Antigravity App](https://antigravity.google/download/) 使用自带的简体中文界面。无需下载翻译包，无需另装一份客户端，原版应用文件和 Google 签名保持不变。

这是一个非官方工具，适用于 **Antigravity App**。Antigravity IDE 和网页版不在支持范围内。

## 先选一种用法

| 对比项 | 手动启动 | 自动中文 |
| --- | --- | --- |
| 适合 | 先试用，或希望只启动一次 | 想继续点 Dock 或「应用程序」里的官方图标 |
| 操作 | 每次双击 `中文启动.command` | 双击一次 `安装自动中文.command`，以后照常打开官方 App |
| 启动过程 | 一次启动，直接显示中文 | **原版会自动退出并重新打开一次** |
| 随登录运行 | 否 | 是，仅对当前 macOS 用户生效 |

> [!IMPORTANT]
> 两种模式都会使用本机调试管道，助手在运行期间拥有客户端调试权限。请只运行你信任的代码。助手不会额外开放网络调试端口。详见[工作原理与权限](#工作原理与权限)。

## 快速开始

### 1. 准备原版应用和脚本

1. 打开 [Google 官方下载页](https://antigravity.google/download/)，选择 macOS 下的 **Antigravity App**。打开下载的镜像，把里面的 `Antigravity.app` 拖到「应用程序」。自动模式要求应用位于 `/Applications/Antigravity.app`。
2. 正常打开原版一次，完成首次启动确认。保存工作，按 **⌘Q** 完全退出。只点窗口左上角的红色关闭按钮，应用可能仍在后台运行。
3. 在本仓库页面选择 **Code → Download ZIP**，解压后打开项目文件夹。保留三个 `.command` 文件和 `src/` 目录的相对位置。

脚本使用 `/usr/bin/python3`，无需安装第三方 Python 包。自动模式还需要 Clang 和 macOS SDK 来编译监听器。如果系统提示缺少开发工具，可在终端运行 `xcode-select --install`，安装完成后再继续。

### 2. 启用中文

**建议第一次先试用。** 双击 `中文启动.command`。等终端提示「已为 Google 原版加载简体中文」后即可关闭终端。打开应用内的设置页面，确认能看到「设置」等中文文案。手动启动只对本次运行生效。

**想以后直接点官方图标进中文**，按 ⌘Q 退出后双击 `安装自动中文.command`。看到「已启用简体中文和登录自启」后，从「应用程序」或 Dock 打开原版。首次出现的窗口可能短暂关闭，请等它重新打开后再开始工作，无需连续点击图标。

### 3. 恢复默认语言

- **手动模式**下，按 ⌘Q 退出，再直接打开官方 App。
- **自动模式**下，按 ⌘Q 退出，双击 `卸载自动中文.command`，再打开官方 App。卸载会移除当前用户的登录项、助手运行文件和状态日志，保留官方应用、账户和对话数据。

仅删除下载的项目文件夹不会停用已安装的助手。如果已经删掉，请重新下载并解压本项目，再运行卸载脚本。

## 兼容性与更新

已在 **Apple Silicon · macOS 27 · Antigravity App 2.41.2** 上验证中文加载、退出后再次启动、助手卸载和重装。Intel Mac 及其他客户端版本尚未验证。

- **为什么还有英文？** 2.41.2 内置的简体中文语言包有 6,957 条词条，其中 605 条与英文版本相同。部分原生菜单和远程窗口也可能显示英文。
- **还能更新官方 App 吗？** 原版仍使用官方更新机制。实测更新检查正常，当时没有可用的新版本，尚未验证跨版本升级。新版若改变语言加载方式，助手可能需要适配。
- **怎么更新助手？** 下载并解压新版项目。手动模式直接使用新版脚本。自动模式先按 ⌘Q 退出应用，再运行新版的 `安装自动中文.command`，让已部署的助手也更新。

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 提示找不到应用或要求正式安装 | 在 Finder 的「应用程序」里确认文件是 `Antigravity.app`。如果只看到 `Antigravity.dmg`，请打开它并把里面的 App 拖出来。 |
| 提示应用仍在运行 | 切回 Antigravity，按 ⌘Q，等它完全退出后再执行脚本。 |
| 手动启动有中文，点官方图标仍是英文 | 手动启动不会安装登录项。要让官方图标自动启用中文，请安装自动模式，并检查 macOS 是否允许助手在后台运行。 |
| 更新或通过链接打开后显示英文 | 保存工作并按 ⌘Q 退出，从「应用程序」重新打开。带文件、链接或特殊启动参数的请求可能会被助手跳过。 |
| 提示语言开关或资源结构变化 | 先使用原版默认语言。反馈问题时请附上客户端版本和具体报错。 |
| 终端提示 `Permission denied` | 如果脚本缺少执行权限，请在解压后的项目根目录运行下方命令。 |

```sh
chmod +x 中文启动.command 安装自动中文.command 卸载自动中文.command
```

<details>
<summary>查看自动模式的运行状态和日志</summary>

在终端运行以下命令，查看当前用户的登录项状态和最近 20 行日志。

```sh
launchctl print "gui/$(id -u)/local.antigravity.zhcn.autostart"
tail -n 20 "$HOME/Library/Logs/local.antigravity.zhcn.autostart.log"
```

| 日志内容 | 含义 |
| --- | --- |
| `Ready` | 监听器已启动，正在等待应用打开。 |
| `zh-CN loaded` | 助手已为本次启动加载中文界面脚本。 |
| `Preflight failed. Leaving the original open.` | 启动前检查未通过，助手保留原版窗口。 |
| `Quit not confirmed. No relaunch.` | 未确认应用退出，助手没有启动第二个实例。 |

提交 Issue 时，请说明 Mac 芯片、macOS 版本、Antigravity 版本、启动方式和复现步骤。只附相关报错，先移除用户名、本机路径、令牌和对话内容。

</details>

## 工作原理与权限

1. [启动器](src/launcher.py) 校验 Google 应用签名，从本机客户端读取内置界面资源，核对中英文语言包的词条键和语言开关。
2. 自动模式下，[监听器](src/Watcher.m) 收到 macOS 的应用启动通知时，原版进程已经启动。它检查启动参数和资源兼容性，请求应用正常退出，再调用启动器打开同一份原版。这就是自动模式需要重开一次的原因。
3. 启动器通过 `--remote-debugging-pipe` 与客户端通信。仅当本地界面返回的 `main.js` 与安装包中的脚本完全一致时，助手才在内存中启用语言开关并指定 `zh-CN`。原版文件和语言包保持原样。

[安装器](src/installer.py) 在本机编译监听器，并将助手部署到当前用户的资源库。仓库不分发 Google 客户端、语言包或预编译的监听器。

| 用途 | 本机路径 |
| --- | --- |
| 登录项 | `~/Library/LaunchAgents/local.antigravity.zhcn.autostart.plist` |
| 运行文件 | `~/Library/Application Support/Antigravity-ZH-Helper/` |
| 状态日志 | `~/Library/Logs/local.antigravity.zhcn.autostart.log` |

## 免责声明

本项目与 Google 无隶属关系。

## 开源协议

本项目的代码采用 [MIT License](LICENSE)。该许可不涵盖 Google Antigravity 客户端、内置语言包及其他第三方资源。
