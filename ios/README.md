# Research Hub · iPhone 桌面与锁屏小组件（Scriptable）

无需付费 Apple Developer 账号，借助 iOS 免费应用 **[Scriptable](https://apps.apple.com/app/scriptable/id1405459188)** 即可在 iPhone 主屏幕与锁屏添加与系统原生设计一致的无色毛玻璃小组件（自动随 iOS 深色 / 浅色模式切换，支持离线缓存）。

## 支持尺寸

| 尺寸 | 展示内容 |
| --- | --- |
| **大号（Large · 推荐）** | **完整科研工作台总览 Bento 布局**：顶部状态栏 + **AI Agent 实时额度横条**（进度条与重置倒计时）+ 中部双栏（**实验 & GPU 遥测** ｜ **CCF A 截稿倒计时**）+ **论文雷达精选** + **科技快讯 & Idea Bank 底栏**；点击不同模块直达 WebApp 对应分区 |
| **中号（Medium）** | 左栏 AI Agent 多窗口额度条 + 右栏实验运行数、最近 CCF A 截稿与最新顶会论文 |
| **小号（Small）** | 主力 AI Agent 额度进度条 + 运行中实验 / GPU 数 + 最近一场截稿倒计时 |
| **锁屏矩形（Lock Screen）** | Agent / 实验状态 + 最近截稿提醒 |

## 30 秒安装步骤

1. 在 iPhone App Store 安装免费应用 **Scriptable**。
2. 在电脑或手机打开 Research Hub **「设置 → 远程连接与 iPhone PWA」**，点击 **「iPhone 桌面小组件」** → **「复制 Scriptable 脚本」**（已自动填入你当前的工作台地址；也可直接使用本目录下的 `ResearchHubWidget.js`）。
3. 打开 Scriptable → 点击右上角 **`+`** → 粘贴代码 → 点击顶部标题重命名为 **`Research Hub`** → 点击右上角 `Done`（可直接点右下角运行按钮预览大/中/小号效果）。
4. 长按 iPhone 桌面空白处 → 点击左上角 **`+`** → 搜索 **Scriptable** → 选择 **大号（Large）** 添加到主屏幕。
5. 长按刚添加的小组件 → **编辑小组件（Edit Widget）**：
   - **Script**：选择 `Research Hub`
   - **When Interacting**：保持 `Open URL`
   - **Parameter**（可选）：
     - 若工作台未设密码且从设置页复制脚本，**留空即可**；
     - 若设置了 `RESEARCH_HUB_PASSWORD`，填入：`https://你的域名|你的阅读密码`
