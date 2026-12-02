# Research Hub · 科研工作台

一个给实验室服务器、桌面浏览器和 iPhone 共用的中文工作台。训练进程通过轻量采集器上报到同一台服务器；两端打开同一个地址，就能看见同一份日志、进度、显卡与订阅数据。

![桌面工作台，左侧为实验和 GPU，中间为截稿和科技快讯，右侧为论文雷达](docs/workspace.webp)

## 翻页与研究助手

- 底部圆点和顶部导航可切换六个页面。手机可左右滑动；键盘可在分页区用方向键切换。右上角的尺寸控件分别设置宽度与高度，尺寸偏好保存在当前浏览器，方便桌面与手机各用合适的尺寸。
- Idea Bank 按论文归档精读第 13 节的研究设想，保存来源与原文。点入卡片可编辑标题和内容；手机和电脑共用服务器版本。
- 右上角打开 AI 助手，或在论文详情点“问 AI 助手”携带当前精读。不同提供方与不同论文的对话分开保存。发送论文问题时，所选提供方会收到该问题、当前精读及相应的近期对话。
- 助手支持 OpenAI、Gemini、Anthropic API 和 OpenAI 兼容接口，也可调用在运行服务的账户下登录的官方 Codex、Gemini、Claude CLI。API 密钥可通过服务器环境变量或私有工作台设置。环境变量优先。网页保存的密钥在服务器本地受限权限的 SQLite 文件中，备份数据目录时也应保护这些密钥。服务部署在公网时请使用 HTTPS 和阅读密码或私有身份代理。
- 额度面板显示供应商提供的限速或订阅窗口、观测时间、下次触发及最近一次发送结果。已核验窗口耗尽后，后台会在重置时间到达时尝试发送一次 `hi`；也可关闭或手动指定时间。服务运行期间即使浏览器关闭也会执行。供应商可能对此请求计费。

- 科研助手的多模型协作允许独立选择分析、评审和综合角色。前两个角色并行，各自提交报告后由第三个角色综合。任务和过程可在其他设备重新打开。协作按角色调用相应供应商，使用这些供应商各自的额度。[Orca 参考项目](https://github.com/stablyai/orca)
- 初次打开显示紧凑横条，悬停或点按展开摘要，随后可打开完整蓝色毛玻璃工作台。网页可记住展开状态。macOS 的原生应用可固定完整窗口并跨桌面显示。

[Apple 端构建与接入](Apple/README.md) · [AI 服务配置](docs/providers.md) · [额度监控](docs/quota.md)

## 本机启动

需要 Linux、Python 3.10+ 和系统时区数据库。页面、中文论文精读、字体和公式渲染资源随仓库提供。打开工作台本身无需 npm、数据库服务或模型凭据。

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 server.py
```

打开 http://127.0.0.1:3000 。默认启动后立即同步，之后每 30 分钟更新新闻和截稿，每天北京时间 08:00 更新论文。若服务在预定时间关机，下次启动会补刷最新选单。使用 `python3 server.py --no-updates` 可仅浏览已有数据。初次启动可阅读仓库中带日期的已核验快照。

## 让 iPhone 和 GPU 服务器访问

将工作台运行在一台常开的机器上，用 HTTPS 域名反向代理到服务器的 `127.0.0.1:3000`。在 iPhone Safari 和电脑打开同一个 HTTPS 地址，使用用户名 `hub` 和设置的阅读密码。Safari 的“分享 → 添加到主屏幕”可以保存入口。

在服务端 Bash 设置两个不同的凭据，再启动服务：

```bash
read -rsp '阅读密码: ' RESEARCH_HUB_PASSWORD
echo
read -rsp '采集令牌: ' RESEARCH_HUB_AGENT_TOKEN
echo
export RESEARCH_HUB_PASSWORD RESEARCH_HUB_AGENT_TOKEN
python3 server.py
```

域名已指向主机时，例如可用以下 Caddy 配置。将示例域名替换为自己的域名，云防火墙只需允许 HTTPS 服务所需的端口。实际密码和令牌存放在服务器的受限环境文件中。

```caddyfile
hub.example.com {
    reverse_proxy 127.0.0.1:3000
}
```

### 接入训练任务

在运行训练的机器检出仓库，设置 `RESEARCH_HUB_URL` 为工作台 HTTPS 地址、`RESEARCH_HUB_AGENT_TOKEN` 为相同采集令牌。将原有启动命令放在包装器的 `--` 后，或将它写入 Slurm 作业脚本：

```bash
python3 -m experiments.agent run --name baseline -- python3 -u train.py
```

包装器自动注册、记录 stdout/stderr、识别进度并返回训练进程的退出码。后台持续监控空闲显卡可运行 `python3 -m experiments.agent monitor`。更多设置见[实验与 GPU 接入说明](experiments/README.md)。

## 来源与更新

| 板块 | 依据 | 查看方式 |
| --- | --- | --- |
| 会议截稿 | CCFDDL 的 CCF A 分类及各轮投稿时间 | 本地时区倒计时、原时区、会议官网 |
| 科技快讯 | 机器之心公众号的 Wechat-Scholar RSS 镜像、在花科技圈公开频道 @zaihuapd | 可按来源筛选，点开微信或 Telegram 原文 |
| 论文雷达 | Embodied AI Radar 索引与已支持的 CCF A 主会官方节目单交叉核对 | 按 arXiv 首发顺序取最近五篇符合报告等级的论文，展示官方记录、PDF、十三节中文精读及公式 |

已有完整精读会复用。当天没有新入选论文时仍可阅读最近一期；符合条件的不足五篇时展示实际数量。新精读需要 Poppler 的 `pdftotext` 和一个已配置的 AI 提供方。在 AI 助手中选择精读服务后，对新论文和失败重试生效。部署账户需能访问 arXiv、会议官网与所选检索服务。生成失败的条目会显示状态，可单独重试。

```bash
python3 -m feeds.sync
python3 papers/refresh.py --discover-only
python3 papers/refresh.py
```

[新闻与截稿来源](feeds/README.md) · [论文筛选与精读流程](papers/README.md) · [十三节精读提示词](papers/prompt.md)

## 持久化

默认运行数据写入仓库内忽略提交的 `data/`，可以用 `RESEARCH_HUB_DATA_DIR` 指定持久卷。实验和日志使用 SQLite，内容更新通过原子替换 JSON 快照发布。备份时停止服务后复制整个数据目录，或对运行中的 SQLite 使用其在线备份工具。生产主机可用现有服务管理器托管 `python3 /绝对路径/research-hub/server.py`，并把 Codex 可执行文件所在目录加入服务的 PATH。

### Linux 自动启动示例

若仓库放在 `~/research-hub`，可以使用附带的 systemd 用户服务。先建立仅自己可读的环境文件，把上面两个环境变量以 `名称=值` 形式写入；若 Codex 通过 npm 或其他用户级工具安装，也在文件中写入能找到 `codex` 的完整 `PATH`。然后启用服务：

```bash
install -d -m 700 ~/.config/research-hub
touch ~/.config/research-hub/server.env
chmod 600 ~/.config/research-hub/server.env
${EDITOR:-vi} ~/.config/research-hub/server.env
install -Dm644 deploy/research-hub.service ~/.config/systemd/user/research-hub.service
systemctl --user daemon-reload
systemctl --user enable --now research-hub.service
journalctl --user -u research-hub.service -n 30
```

需要用户登出后仍持续运行时，在允许使用 systemd lingering 的主机上为该服务账户启用 `loginctl enable-linger`。工作台在服务启动时即恢复订阅和每日论文任务。
