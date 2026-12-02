# Research Hub for macOS

原生应用支持 macOS 14 及以上系统。在屏幕顶部悬停可展开科研摘要，在完整窗口中可调整大小、固定到桌面并在重启后恢复。Mac 和 iPhone PWA 连接同一个 Research Hub 服务。[iPhone PWA 安装](../README.md#在-iphone-上安装-pwa)

## 下载与构建

GitHub Actions 打包并验证适用于 Apple Silicon 和 Intel Mac 的通用应用包。构建包使用临时签名。对外分发时可使用 Apple 开发者签名和公证。[macOS 构建和下载](https://github.com/orbit-nomad/research-hub/actions/workflows/apple.yml)

在安装 Xcode 的 Mac 上执行。

```bash
brew install xcodegen
cd Apple
xcodegen generate
open ResearchHub.xcodeproj
```

在 Xcode 选择 `ResearchHubMac` Scheme。在应用的连接设置输入常开服务的 HTTPS 地址、用户名 `hub` 和服务端 `RESEARCH_HUB_PASSWORD`。密码通过 macOS 钥匙串保存，菜单栏图标提供连接设置、切换显示器和固定工作台命令。连接设置还可复制 iPhone 入口，或启用登录时启动。当系统要求批准时，可在同一窗口打开 macOS 登录项设置。[服务端配置](../README.md#让-iphone-和-gpu-服务器访问)

[Agent HUD 参考项目](https://github.com/jazzenchen/agent-hud-open)
