<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="docs/hero-light.svg" />
  <img src="docs/hero-dark.svg" alt="Research Hub · 个人全平台 AI 科研工作台" width="100%" />
</picture>

<br /><br />

<p>
  <a href="README.md"><img src="https://img.shields.io/badge/%E7%AE%80%E4%BD%93%E4%B8%AD%E6%96%87-%E5%BD%93%E5%89%8D-18181b?style=for-the-badge&labelColor=27272a" alt="简体中文" /></a>
  &nbsp;
  <a href="README_EN.md"><img src="https://img.shields.io/badge/English-Switch-e4e4e7?style=for-the-badge&labelColor=f4f4f5" alt="Switch to English" /></a>
</p>

<p>
  <img src="https://img.shields.io/badge/macOS-SwiftUI%20%2B%20AppKit-2c2c2e?style=flat-square&labelColor=18181b&logo=apple&logoColor=white" alt="macOS" />
  <img src="https://img.shields.io/badge/iPhone%20%2F%20iPad-Standalone%20PWA-2c2c2e?style=flat-square&labelColor=18181b&logo=safari&logoColor=white" alt="iPhone PWA" />
  <img src="https://img.shields.io/badge/iPhone%20Widgets-Scriptable-2c2c2e?style=flat-square&labelColor=18181b&logo=apple&logoColor=white" alt="iPhone Widgets" />
  <img src="https://img.shields.io/badge/Backend-Python%203.10%2B%20%7C%20SQLite-2c2c2e?style=flat-square&labelColor=18181b&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/Design-Colorless%20Liquid%20Glass-2c2c2e?style=flat-square&labelColor=18181b" alt="Design System" />
</p>

<p>
  <a href="#系统架构"><b>系统架构</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#核心能力"><b>核心能力</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#视觉预览"><b>视觉预览</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#iphone-桌面与锁屏小组件"><b>iPhone 小组件</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#跨端能力矩阵"><b>跨端体验</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#30-秒快速启动"><b>快速启动</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#进阶部署指南"><b>部署指南</b></a> &nbsp;&nbsp;·&nbsp;&nbsp;
  <a href="#文档索引"><b>文档索引</b></a>
</p>

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/frame-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/frame-light.png" />
  <img src="docs/frame-dark.png" alt="Research Hub 科研工作台总览" width="96%" />
</picture>

<br />
<sub><i>随 GitHub 外观自动切换深浅预览 · 零蓝偏纯无色 Liquid Glass 科研工作台</i></sub>

<br /><br />

<table>
  <tr>
    <td align="center" width="25%"><br /><img src="docs/icons/kpi-zero.svg" width="26" height="26" alt="" /><br /><br /><strong>0 构建依赖</strong><br /><sub>纯 Python + 原生 Web，开箱即用</sub><br /><br /></td>
    <td align="center" width="25%"><br /><img src="docs/icons/kpi-paper.svg" width="26" height="26" alt="" /><br /><br /><strong>14 节论文精读</strong><br /><sub>含导师级「0. 全局认知」与 KaTeX</sub><br /><br /></td>
    <td align="center" width="25%"><br /><img src="docs/icons/kpi-hud.svg" width="26" height="26" alt="" /><br /><br /><strong>多 Agent 额度 HUD</strong><br /><sub>本机 CLI + API 中转同时实时监控</sub><br /><br /></td>
    <td align="center" width="25%"><br /><img src="docs/icons/kpi-sync.svg" width="26" height="26" alt="" /><br /><br /><strong>全平台统一同步</strong><br /><sub>macOS 原生 · iPhone PWA &amp; 小组件</sub><br /><br /></td>
  </tr>
</table>

</div>

<br />

> [!NOTE]
> **Research Hub** 专为具身智能、世界模型、视频生成与深度学习研究者打造，将 **AI Agent 实时额度监控、GPU 与训练实验遥测、CCF A 会议截稿、顶会论文 14 节精读、科技快讯、Idea Bank、iPhone 桌面/锁屏小组件与分屏多模型科研助手** 收敛于一套本地优先、极简克制的个人科研操作中心。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 系统架构

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/frame-arch-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="docs/frame-arch-light.png" />
    <img src="docs/frame-arch-dark.png" alt="Research Hub 系统架构图" width="96%" />
  </picture>
  <br />
  <sub><i>系统架构图随 GitHub 深浅主题自动适配 · 三端共享单节点轻量 Python 后端</i></sub>
</div>

<br />

<table>
  <tr>
    <td width="33.3%" valign="top">
      <br />
      <strong>① 多端统一客户端（Clients）</strong>
      <p>macOS 原生客户端（SwiftUI + AppKit + 刘海悬浮 HUD）、iPhone / iPad 独立全屏 PWA 与 Scriptable 桌面/锁屏小组件，以及桌面浏览器通过 HTTPS 或 Tailscale 访问同一套后端状态。</p>
    </td>
    <td width="33.3%" valign="top">
      <br />
      <strong>② 轻量核心引擎（Core）</strong>
      <p>单文件 <code>scripts/server.py</code> 承担 API、ETag 增量同步、<code>/api/widget</code> 精简聚合与鉴权；SQLite + 原子替换 JSON 持久化实验、额度、对话与灵感；内置三角色并行协作引擎。</p>
    </td>
    <td width="33.3%" valign="top">
      <br />
      <strong>③ 基础设施桥接（Infra &amp; Feeds）</strong>
      <p>GPU 节点通过离线 Spool 队列可靠上报训练日志；并发探测本机 Codex / Claude CLI 与 API 中转额度；定时同步 CCFDDL、科技快讯、顶会节目单并直写 Zotero。</p>
    </td>
  </tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 核心能力

<table>
  <tr>
    <td width="33.3%" valign="top">
      <h4><img src="docs/icons/glass.svg" width="22" height="22" align="absmiddle" alt="" /> &nbsp;纯无色 Liquid Glass 设计系统</h4>
      <p>深色 / 浅色 / 跟随系统三态持久化锁定，零蓝紫偏色；外层窗口、模块面板与子卡片共用透明度和模糊设置。毛玻璃效果以 macOS 原生菜单和弹出面板为参考，正文与数据分别使用系统字体和等宽字体，Apple 设备上优先采用 SF Pro 与苹方。桌面设置页将 Zotero 和远程连接卡片堆叠在外观卡片旁，两列上下对齐。</p>
      <sub>→ <a href="DESIGN.md">设计系统规范（DESIGN.md）</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4><img src="docs/icons/quota.svg" width="22" height="22" align="absmiddle" alt="" /> &nbsp;多 AI Agent 实时额度 HUD</h4>
      <p>总览顶部紧凑横条同时展示本机全部已连接 AI Agent（Codex CLI、Claude Code CLI、Gemini CLI 及 API 账户）的多窗口用量、重置倒计时与一键并发检测。</p>
      <sub>→ <a href="docs/quota.md">额度监控</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4><img src="docs/icons/papers.svg" width="22" height="22" align="absmiddle" alt="" /> &nbsp;全局认知 × 14 节论文精读</h4>
      <p>交叉核验 Embodied AI Radar 与 CCF A 主会官方节目单；新增导师级「<b>0. 全局认知</b>」（问题 / 第一性原理思想 / 证据 / 启发）、粘性目录、KaTeX 公式与 Zotero 归档。</p>
      <sub>→ <a href="scripts/papers/prompt.md">14 节精读提示词</a></sub>
    </td>
  </tr>
  <tr>
    <td width="33.3%" valign="top">
      <h4><img src="docs/icons/sidebar.svg" width="22" height="22" align="absmiddle" alt="" /> &nbsp;可调宽分屏 AI 科研助手</h4>
      <p>右侧不遮挡分屏展开并支持拖拽调宽；支持单模型论文精读问答与三角色多模型协作（分析员 + 独立评审并行 → 综合主笔裁决），兼容官方 CLI 与中转站多账户。</p>
      <sub>→ <a href="docs/providers.md">AI 渠道与中转配置</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4><img src="docs/icons/gpu.svg" width="22" height="22" align="absmiddle" alt="" /> &nbsp;实验监控 &amp; SQLite 离线 Spool</h4>
      <p>一行包装训练命令或 Slurm 作业脚本即可追踪进度、stdout/stderr 与多机 NVIDIA GPU 指标；断网自动暂存本地队列，恢复连接后按序补传不丢日志。</p>
      <sub>→ <a href="scripts/experiments/README.md">实验与 GPU 接入指南</a></sub>
    </td>
    <td width="33.3%" valign="top">
      <h4><img src="docs/icons/radar.svg" width="22" height="22" align="absmiddle" alt="" /> &nbsp;截稿、快讯、Idea Bank 与 ⌘K</h4>
      <p>CCF A 截稿精准聚焦具身智能、世界模型、视频生成与深度学习顶会（CVPR / ICCV / NeurIPS / ICML / ICLR / AAAI / IJCAI / ACL / SIGGRAPH / ACM MM）；快讯分页并抓取首段；自动沉淀灵感到 Idea Bank；按 <kbd>⌘</kbd> <kbd>K</kbd> 秒搜全站。</p>
      <sub>→ <a href="scripts/feeds/README.md">数据源与同步说明</a></sub>
    </td>
  </tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 视觉预览

### 深浅双色无色毛玻璃

<table>
  <tr>
    <td width="50%" align="center" valign="top">
      <img src="docs/frame-dark.png" alt="深色无色烟熏毛玻璃" width="100%" />
      <br /><sub><b>Dark Mode</b> · 纯中性黑灰烟熏玻璃 × 3×2 严格对齐总览</sub>
    </td>
    <td width="50%" align="center" valign="top">
      <img src="docs/frame-light.png" alt="浅色无色晶透毛玻璃" width="100%" />
      <br /><sub><b>Light Mode</b> · 纯白晶透玻璃 × 语义色克制表达</sub>
    </td>
  </tr>
</table>

### AI Agent 额度监控与不遮挡分屏侧边栏

<table>
  <tr>
    <td width="63%" align="center" valign="middle">
      <img src="docs/frame-sidebar.png" alt="分屏 AI 侧边栏与全部 Agent 额度一览" width="100%" />
    </td>
    <td width="37%" valign="middle">
      <h4>专为桌面深度阅读与并行协作设计</h4>
      <ul>
        <li><b>无级拖拽调宽</b>：左侧边缘常驻微妙拖拽把手，双击还原默认宽度。</li>
        <li><b>Apple 单行分段控件</b>：<code>对话 | 协作 | 模型 | 额度</code> 零折行清晰切换。</li>
        <li><b>全部 Agent 额度一览</b>：点总览任意 Agent 卡片直达对应渠道额度详情。</li>
        <li><b>统一语义色进度条</b>：正常绿 · ≥75% 琥珀预警 · ≥95% 红色告警。</li>
      </ul>
    </td>
  </tr>
</table>

### Spotlight `⌘K` 命令面板 & iPhone Standalone PWA

<table>
  <tr>
    <td width="65%" align="center" valign="middle">
      <img src="docs/frame-cmdk.png" alt="Spotlight 风格 ⌘K 命令面板" width="100%" />
      <br /><sub><b>⌘K 全局命令面板</b> · 秒搜论文 / 截稿 / 快讯 / 灵感，一键切换外观与检测额度</sub>
    </td>
    <td width="35%" align="center" valign="middle">
      <img src="docs/frame-mobile.png" alt="iPhone Standalone PWA" width="236" />
      <br /><sub><b>iPhone PWA</b> · 独立全屏、灵动岛安全区与原生底部 Tab Bar</sub>
    </td>
  </tr>
</table>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## iPhone 桌面与锁屏小组件

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/widget-showcase-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/widget-showcase-light.svg" />
    <img src="docs/widget-showcase-dark.svg" alt="Research Hub iPhone Scriptable 全尺寸桌面与锁屏小组件" width="100%" />
  </picture>
  <br />
  <sub><i>无需付费 Apple Developer 账号 · 基于免费 iOS 应用 Scriptable，纯无色玻璃自动随 iOS 深浅色切换</i></sub>
</div>

<br />

<table>
  <tr>
    <td width="25%" valign="top">
      <strong><img src="docs/icons/widget.svg" width="18" height="18" align="absmiddle" alt="" /> &nbsp;大号（Large · 推荐）</strong>
      <p><sub>完整科研工作台总览 Bento：AI Agent 实时额度胶囊条、实验运行数 &amp; GPU 显存负载、CCF A 截稿倒计时、论文雷达精选与快讯/灵感底栏，点击各区直达 WebApp 对应模块。</sub></p>
    </td>
    <td width="25%" valign="top">
      <strong>中号（Medium）</strong>
      <p><sub>双栏紧凑简报：左栏同时展示主力 AI Agent 多窗口额度条，右栏聚合运行中实验、最近顶会截稿与最新 CCF A 论文。</sub></p>
    </td>
    <td width="25%" valign="top">
      <strong>小号（Small）</strong>
      <p><sub>极简桌面盯盘：主力 Agent 实时配额进度条、活跃训练任务与下一场会议截稿倒计时一屏掌握。</sub></p>
    </td>
    <td width="25%" valign="top">
      <strong>锁屏（Lock Screen）</strong>
      <p><sub>原生 <code>accessoryRectangular</code> 锁屏矩形组件，亮屏即可查看主力 Agent 用量、实验状态与最近截稿提醒。</sub></p>
    </td>
  </tr>
</table>

> [!TIP]
> **应用内一键零配置安装**：在 Research Hub 进入 **设置 → 远程连接与 iPhone PWA → 预览与安装**（或按 <kbd>⌘</kbd> <kbd>K</kbd> 搜索「小组件」），即可使用当前真实数据实时预览大/中/小号小组件效果，并**一键复制已自动注入服务器地址的 Scriptable 脚本**（后端由 `GET /api/widget` 与 `GET /widget/ResearchHub.js` 提供轻量 ~1.7 KB 聚合与离线缓存支持）。详见 [ios/README.md](ios/README.md) 与 [ios/ResearchHubWidget.js](ios/ResearchHubWidget.js)。

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 跨端能力矩阵

| 能力特性 | macOS 原生客户端 | iPhone / iPad PWA | 桌面浏览器 |
| --- | :---: | :---: | :---: |
| 纯无色 Liquid Glass（深色 / 浅色 / 跟随系统） | ✅ | ✅ | ✅ |
| 刘海悬浮 HUD / 桌面小组件 | ✅ 原生刘海 HUD | ✅ Scriptable 大/中/小/锁屏小组件 | 网页横条 HUD |
| 多 AI Agent 实时额度总览 & 一键检测 | ✅ | ✅ | ✅ |
| 可拖拽调宽分屏 AI 助手 & 三角色协作 | ✅ | 全屏毛玻璃抽屉 | ✅ |
| 14 节论文精读（全局认知 + KaTeX + Zotero） | ✅ | ✅ | ✅ |
| <kbd>⌘</kbd> <kbd>K</kbd> 全局命令面板 & 键盘导航 | ✅ | 搜索按钮唤起 | ✅ |
| 零付费苹果开发者账号（免签名费 / 本地 Ad-hoc） | ✅ | ✅ | ✅ |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 30 秒快速启动

仅需 **Python 3.10+**（macOS / Linux 均可直接运行）。前端样式、已核验中文论文快照与离线 KaTeX 字体均随仓库提供，**无需 Node 打包、无需数据库服务、无需先配置模型 API Key**。

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 -m scripts.server
```

访问 **http://127.0.0.1:3000** 即可进入完整工作台。

> [!TIP]
> 默认启动后立即同步一次，随后每 30 分钟更新快讯与截稿、每天北京时间 `08:00` 更新论文雷达。如果只想离线快速浏览仓库内置快照，运行 `python3 -m scripts.server --no-updates`。

### 效率快捷键

| 快捷键 | 动作 |
| --- | --- |
| <kbd>⌘</kbd> <kbd>K</kbd> / <kbd>Ctrl</kbd> + <kbd>K</kbd> | 唤起 / 收起 Spotlight 风格全局命令与搜索面板 |
| <kbd>↑</kbd> / <kbd>↓</kbd> + <kbd>Enter</kbd> | 在命令面板中快速定位并执行 |
| <kbd>Esc</kbd> | 关闭命令面板、论文精读弹窗或右侧 AI 侧边栏 |
| 拖拽侧边栏左边缘 / 双击 | 无级调节 AI 侧边栏宽度 / 恢复默认宽度 |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 进阶部署指南

<details>
<summary><b>1. 远程 HTTPS / Tailscale 部署（供 iPhone 与多设备共享）</b></summary>

<br />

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

<details>
<summary><b>2. 在 iPhone 上安装为独立全屏 App（Standalone PWA）</b></summary>

<br />

1. 在 iPhone Safari 打开你的 HTTPS 地址并登录（用户名 `hub` + 阅读密码）。
2. 点击底部 **分享 → 添加到主屏幕**（确认开启「作为网页 App 打开」）。
3. 从主屏幕图标启动即可获得独立全屏、适配灵动岛与底部原生毛玻璃 Tab Bar 的应用体验。

</details>

<details>
<summary><b>3. 添加 iPhone 桌面与锁屏小组件（Scriptable · 免开发者账号）</b></summary>

<br />

1. 在 App Store 安装免费的 **[Scriptable](https://apps.apple.com/app/scriptable/id1405459188)**。
2. 在电脑或手机打开 Research Hub **设置 → 远程连接与 iPhone PWA → 预览与安装**，点击 **复制 Scriptable 脚本**（已自动填入当前工作台地址；或直接使用 [ios/ResearchHubWidget.js](ios/ResearchHubWidget.js)）。
3. 打开 Scriptable → 点右上角 **`+`** → 粘贴代码并重命名为 **`Research Hub`** → 保存（点右下角运行可立即在 App 内预览大/中/小号效果）。
4. 长按 iPhone 桌面空白处 → 点左上角 **`+`** → 搜索 **Scriptable** → 选择 **大号（Large，推荐）** / 中号 / 小号添加至桌面（锁屏同理添加矩形组件）。
5. 长按小组件 → **编辑小组件（Edit Widget）** → `Script` 选 **`Research Hub`**，`When Interacting` 保持 `Open URL`；若启用了阅读密码，在 `Parameter` 填入 `https://你的域名|你的阅读密码` 即可。

详见 [ios/README.md](ios/README.md)。

</details>

<details>
<summary><b>4. 接入 GPU 训练服务器（支持 Slurm 与断网自动续传）</b></summary>

<br />

在 GPU 服务器检出本仓库，配置 `RESEARCH_HUB_URL` 与一致的 `RESEARCH_HUB_AGENT_TOKEN`：

```bash
# 包装任意训练脚本（自动上报日志、识别进度并透传原退出码）
python3 -m scripts.experiments.agent run --name baseline -- python3 -u train.py

# 后台持续监控本机 NVIDIA GPU 算力、显存与温度
python3 -m scripts.experiments.agent monitor
```

详见 [experiments/README.md](scripts/experiments/README.md)。

</details>

<details>
<summary><b>5. macOS 原生客户端构建（刘海 HUD + 免费 Ad-hoc 签名）</b></summary>

<br />

原生 **SwiftUI + AppKit + WKWebView** 实现，支持刘海悬浮横条、窗口置顶、跨桌面显示与登录自启，无需付费苹果开发者账号。详见 [Apple/README.md](Apple/README.md)。

</details>

<details>
<summary><b>6. 手动同步数据源 &amp; Linux systemd 常驻托管</b></summary>

<br />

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

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## 文档索引

| 类别 | 文档链接 |
| --- | --- |
| **设计与原生端** | [DESIGN.md（统一设计系统规范）](DESIGN.md) · [Apple/README.md（macOS 原生构建与接入）](Apple/README.md) · [ios/README.md（iPhone Scriptable 小组件）](ios/README.md) |
| **AI 助手与额度** | [docs/providers.md（多渠道 / 中转站 / CLI 账户）](docs/providers.md) · [docs/quota.md（额度监控）](docs/quota.md) |
| **实验与数据源** | [experiments/README.md（实验与 GPU 接入）](scripts/experiments/README.md) · [feeds/README.md（快讯与截稿来源）](scripts/feeds/README.md) |
| **论文与文献库** | [papers/README.md（顶会筛选机制）](scripts/papers/README.md) · [papers/prompt.md（14 节精读提示词）](scripts/papers/prompt.md) · [docs/zotero-webdav.md（Zotero 同步）](docs/zotero-webdav.md) |

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/divider-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/divider-light.svg" />
    <img src="docs/divider-dark.svg" alt="" width="100%" />
  </picture>
</p>

## MIT 许可证

你可以使用、修改和分发 Research Hub，也可以将其用于商业项目。软件副本或其实质性部分须保留原版权声明和许可声明。软件按现状提供。详见 [MIT 许可证全文](LICENSE)。

<br />

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/footer-dark.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/footer-light.svg" />
    <img src="docs/footer-dark.svg" alt="Research Hub" width="100%" />
  </picture>
  <br /><br />
  <sub>Crafted for deep research focus · Built by <a href="https://github.com/orbit-nomad">orbit-nomad</a> · Inspired by Apple HIG, Linear, <a href="https://github.com/jazzenchen/agent-hud-open">Agent HUD</a> &amp; <a href="https://github.com/stablyai/orca">Orca</a></sub>
</div>
