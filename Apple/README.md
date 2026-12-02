# Research Hub for Apple platforms

本目录包含四个独立应用目标。四端都连接同一个 Research Hub 服务，使用各自的钥匙串条目保存工作台密码。

| Scheme | 最低系统 | 应用内容 |
| --- | --- | --- |
| ResearchHubMac | macOS 14 | 屏幕顶部横条悬停展开，原生摘要显示实验、GPU、论文、截稿和额度。可打开可调整大小的完整工作台，用标题栏的图钉固定在桌面上，并在重启后恢复。 |
| ResearchHubPhone | iOS 17 | iPhone 独立应用，包含工作台、原生额度和连接设置。 |
| ResearchHubPad | iPadOS 17 | iPad 独立应用，使用分栏导航，和 iPhone 共享后端。 |
| ResearchHubWatch | watchOS 10 | 独立 Apple Watch 应用，直接显示实验进度、截稿和额度。在手表设置服务地址。 |

## 下载与构建

GitHub Actions 的 Apple apps 任务保存 macOS 应用包和三个模拟器应用包。macOS 包使用临时本地签名。开发者签名和公证需在分发时提供。[Apple 构建和下载](https://github.com/orbit-nomad/research-hub/actions/workflows/apple.yml)

### 从源代码构建

在安装 Xcode 和相应模拟器／设备 SDK 的 Mac 上执行。

```bash
brew install xcodegen
cd Apple
xcodegen generate
open ResearchHub.xcodeproj
```

选择上表的 Scheme。模拟器构建可关闭代码签名。真机安装在 Xcode 的 Signing & Capabilities 中选择自己的 Team；如果 bundle identifier 已被占用，在 `project.yml` 中设为账户可用的标识后重新生成。签名、TestFlight 和 App Store 发布由 Apple 开发者账户完成。

在应用的连接设置输入常开服务的 HTTPS 地址、用户名 `hub` 和服务端 `RESEARCH_HUB_PASSWORD`。服务配置见[仓库说明](../README.md#让-iphone-和-gpu-服务器访问)。带 ChatGPT 登录中转的云预览用于浏览器访问。独立应用请连接 HTTPS 部署地址。macOS 菜单栏图标提供切换显示器、连接设置和固定工作台命令。watchOS 在应用前台刷新；自动问候由服务端执行。

[Agent HUD 参考项目](https://github.com/jazzenchen/agent-hud-open)
