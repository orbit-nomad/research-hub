<div align="center">

<img src="Apple/Assets.xcassets/AppIcon.appiconset/Orbit-128.png" width="68" height="68" alt="">

<h1>Research Hub</h1>

<p>在 Mac 上看训练日志、读今天的论文，出门后用 iPhone 继续查看同一组实验和研究想法。</p>
<p><a href="#快速启动">快速启动</a> &nbsp;·&nbsp; <a href="#工作台">工作台</a> &nbsp;·&nbsp; <a href="#连接设备">连接设备</a></p>
<p><sub><b>简体中文</b> · <a href="README_EN.md" lang="en">English</a></sub></p>

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/preview-dark.png">
  <img src="docs/preview-light.png" alt="工作台总览，含实验进度、GPU 和 AI 额度" width="100%">
</picture>

## 快速启动

在装有 **Python 3.10+** 的 Mac 或 Linux 主机上运行以下命令。前端和内置论文快照随仓库提供。

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m scripts.server
```

打开 [本机工作台](http://127.0.0.1:3000)。首次试用只想浏览内置数据时，可用 `python3 -m scripts.server --no-updates` 启动。正常运行时，服务每 30 分钟刷新快讯与截稿，每天北京时间 08:00 更新论文选单。

## 工作台

| 研究任务 | 在工作台里怎么做 |
| --- | --- |
| 跟踪训练 | 给训练命令加上实验包装器，即可从桌面或手机看日志、进度和 GPU 显存。断网时，上报队列保存在训练机上。[实验接入](scripts/experiments/README.md) |
| 读论文、留下想法 | 从 Embodied AI Radar 中筛选经会议官网核验的论文，每日选单默认最多 5 篇，可调为 1–20 篇。精读共 14 节，从核心问题讲到最小复现实验，最后的研究想法会归入 Idea Bank，论文可导入 Zotero。[筛选规则](scripts/papers/README.md) · [精读提纲](scripts/papers/prompt.md) · [WebDAV 导入](docs/zotero-webdav.md) |
| 请模型交叉评审 | 在论文旁打开助手，让分析员和评审并行作答，再由主笔综合。可为各角色选择模型，并查看渠道报告的额度窗口与重置时间。[模型接入](docs/providers.md) · [额度说明](docs/quota.md) |
| 安排投稿、追踪动态 | 查看 CCF A 会议截稿及原始时区，浏览机器之心与在花科技圈的更新，点击条目回到原文。[数据来源](scripts/feeds/README.md) |

<details>
<summary><b>分屏助手与 iPhone 工作台</b></summary>

<p align="center">
  <img src="docs/preview-sidebar.png" width="69%" alt="论文旁的 AI 助手">
  <img src="docs/preview-mobile.png" width="20%" alt="iPhone 主屏幕应用">
</p>

</details>

<details>
<summary><b>命令面板与快捷键</b></summary>

| 快捷键 | 动作 |
| --- | --- |
| `⌘K` / `Ctrl+K` | 唤起 / 收起 Spotlight 风格全局命令与搜索面板 |
| `↑` / `↓` + `Enter` | 在命令面板中快速定位并执行 |
| `Esc` | 关闭命令面板、论文精读弹窗或右侧 AI 侧边栏 |
| 拖拽侧边栏左边缘 / 双击 | 无级调节 AI 侧边栏宽度 / 恢复默认宽度 |

![⌘K](docs/preview-cmdk.png)

</details>

## 连接设备

在常开主机运行服务，让 Mac 与 iPhone 连接同一个 HTTPS 地址。Mac 客户端支持悬停展开和桌面固定，iPhone 可从 Safari 添加到主屏幕。

<a id="让-iphone-和-gpu-服务器访问"></a>

<details>
<summary><b>远程 HTTPS / Tailscale 部署（供 iPhone 与多设备共享）</b></summary>

在常开主机设置阅读密码（默认用户名 `hub`）与采集令牌，再用 Caddy / Nginx 或 Tailscale Serve 反代至 `127.0.0.1:3000`：

```bash
read -rsp '阅读密码: ' RESEARCH_HUB_PASSWORD && echo
read -rsp '采集令牌: ' RESEARCH_HUB_AGENT_TOKEN && echo
export RESEARCH_HUB_PASSWORD RESEARCH_HUB_AGENT_TOKEN
export RESEARCH_HUB_PUBLIC_URL="https://hub.example.com" # 可选：设置页一键复制 iPhone 入口
python3 -m scripts.server
```

```caddyfile
hub.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

</details>

<a id="在-iphone-上安装-pwa"></a>

<details>
<summary><b>在 iPhone 上安装为独立全屏 App（Standalone PWA）</b></summary>

1. 在 iPhone Safari 打开你的 HTTPS 地址并登录（用户名 `hub` + 阅读密码）。
2. 点击底部 **分享 → 添加到主屏幕**（确认开启「作为网页 App 打开」）。
3. 从主屏幕图标启动即可获得独立全屏、适配灵动岛与底部原生毛玻璃 Tab Bar 的应用体验。

</details>

<details>
<summary><b>接入 GPU 训练服务器（支持 Slurm 与断网自动续传）</b></summary>

在 GPU 服务器检出本仓库，配置 `RESEARCH_HUB_URL` 与一致的 `RESEARCH_HUB_AGENT_TOKEN`：

```bash
# 包装任意训练脚本（自动上报日志、识别进度并透传原退出码）
python3 -m scripts.experiments.agent run --name baseline -- python3 -u train.py

# 后台持续监控本机 NVIDIA GPU 算力、显存与温度
python3 -m scripts.experiments.agent monitor
```

详见 [GPU 接入指南](scripts/experiments/README.md)。

</details>

<details>
<summary><b>macOS 原生客户端构建（刘海 HUD + 免费 Ad-hoc 签名）</b></summary>

原生 **SwiftUI + AppKit + WKWebView** 实现，支持刘海悬浮横条、窗口置顶、跨桌面显示与登录自启，无需付费苹果开发者账号。详见 [Apple/README.md](Apple/README.md)。

</details>

<details>
<summary><b>手动同步数据源 &amp; Linux systemd 常驻托管</b></summary>

手动触发刷新（生成新精读需安装 Poppler `pdftotext` 并配置至少一个 AI 渠道）：

```bash
python3 -m scripts.feeds.sync
python3 -m scripts.papers.refresh --discover-only
python3 -m scripts.papers.refresh
```

Linux 用户级 `systemd` 常驻托管（运行数据默认写入 `data/`，可用 `RESEARCH_HUB_DATA_DIR` 指定持久卷）：

```bash
install -d -m 700 ~/.config/research-hub
touch ~/.config/research-hub/server.env && chmod 600 ~/.config/research-hub/server.env
# 写入 RESEARCH_HUB_PASSWORD / RESEARCH_HUB_AGENT_TOKEN 及本机 CLI 所在 PATH
install -Dm644 deploy/research-hub.service ~/.config/systemd/user/research-hub.service
systemctl --user daemon-reload
systemctl --user enable --now research-hub.service
```

</details>

<details>
<summary><b>系统架构与设计</b></summary>

浏览器、Mac 客户端和 iPhone PWA 共用 Python 服务。SQLite 保存实验、对话和想法，JSON 快照保存新闻、截稿和论文选单。外观支持浅色、深色和跟随系统，可调整透明度。[设计说明](DESIGN.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/architecture-dark.jpg">
  <img src="docs/architecture-light.jpg" alt="系统架构与设计" width="100%">
</picture>

</details>

---

由 [orbit-nomad](https://github.com/orbit-nomad) 维护。交互设计参考 Apple HIG、Linear、[Agent HUD](https://github.com/jazzenchen/agent-hud-open) 和 [Orca](https://github.com/stablyai/orca)。
