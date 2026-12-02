# Research Hub · 科研工作台

科研工作台提供 macOS 原生应用和 iPhone PWA。两端连接同一个服务，共用实验日志、GPU 状态、截稿、新闻、论文和 Idea Bank。

![桌面工作台，左侧为实验和 GPU，中间为截稿和科技快讯，右侧为论文雷达](docs/workspace.webp)

## 翻页与研究助手

- 底部圆点和顶部导航可切换七个页面。手机可左右滑动；键盘可在分页区用方向键切换。右上角的尺寸控件分别设置宽度与高度，尺寸偏好保存在当前浏览器，方便桌面与手机各用合适的尺寸。
- Idea Bank 按论文归档精读第 13 节的研究设想，保存来源与原文。点入卡片可编辑标题和内容；手机和电脑共用服务器版本。
- 右上角打开 AI 助手，或在论文详情点“问 AI 助手”携带当前精读。不同提供方与不同论文的对话分开保存。发送论文问题时，所选提供方会收到该问题、当前精读及相应的近期对话。
- 助手支持 OpenAI、Gemini、Anthropic API 和 OpenAI 兼容接口，也可调用在运行服务的账户下登录的官方 Codex、Gemini、Claude CLI。API 密钥可通过服务器环境变量或私有工作台设置。环境变量优先。网页保存的密钥在服务器本地受限权限的 SQLite 文件中，备份数据目录时也应保护这些密钥。服务部署在公网时请使用 HTTPS 和阅读密码或私有身份代理。
- 额度面板显示供应商提供的限速或订阅窗口、观测时间、下次触发及最近一次发送结果。已核验窗口耗尽后，后台会在重置时间到达时尝试发送一次 `hi`；也可关闭或手动指定时间。服务运行期间即使浏览器关闭也会执行。供应商可能对此请求计费。

- 科研助手的多模型协作允许独立选择分析、评审和综合角色。前两个角色并行，各自提交报告后由第三个角色综合。任务和过程可在其他设备重新打开。协作按角色调用相应供应商，使用这些供应商各自的额度。[Orca 参考项目](https://github.com/stablyai/orca)
- macOS 原生应用与普通浏览器初次打开时显示紧凑横条，悬停或点按展开摘要，随后可打开完整蓝色毛玻璃工作台。网页可记住展开状态。macOS 的原生应用可固定完整窗口并跨桌面显示。

[macOS 构建与接入](Apple/README.md) · [iPhone PWA 安装](#在-iphone-上安装-pwa) · [AI 服务配置](docs/providers.md) · [额度监控](docs/quota.md) · [设计系统规范](DESIGN.md)

## 设置与 Zotero

「设置」页按通用、显示和远程连接组织。通用可选网页启动视图和数据刷新频率。显示可选三种主题、卡片密度、透明度、背景模糊、动画和额度显示方式。远程连接可诊断当前连接并复制 iPhone 入口。每日精读默认 5 篇，可设为 1–20 篇，下次论文刷新时生效。Mac 和 iPhone 使用同一份服务端设置。

在「设置 → Zotero」配置具备个人文库读写权限的 Zotero API Key，可选填 8 位收藏夹键。连接后，在论文精读详情点「存入 Zotero」，会保存书目、arXiv 来源和 PDF 链接。重复点击会返回已有条目。Zotero 桌面端登录同一账号并同步后可看到条目。[创建 Zotero API Key](https://www.zotero.org/settings/keys)

在「设置 → AI 提供商账户」可为同一个 API 供应商保存多个命名账户，并切换当前账户。账户切换会应用到新的对话、协作和精读调用。对话与额度按账户分别保存。Codex、Claude Code 和 Gemini CLI 保留服务器上的官方登录方式。DeepSeek Harness 使用官方 SDK 和 DeepSeek API Key。[渠道配置](docs/providers.md) · [Orca 账户设置](https://github.com/stablyai/orca/tree/main/src/renderer/src/components/settings/accounts)

Mac 原生连接设置可配置「登录 Mac 时启动」。部署后可选设置 `RESEARCH_HUB_PUBLIC_URL=https://hub.example.com`，让远程连接页复制统一的 iPhone HTTPS 地址。[Agent HUD 设置参考](https://github.com/jazzenchen/agent-hud-open/tree/main/src/packages/app/src/settings)

Zotero 也支持 WebDAV 收件箱模式。论文先通过 WebDAV 传到 Mac，再由同步脚本导入桌面文库。[WebDAV 安装与使用](docs/zotero-webdav.md)

## 本机启动

需要 Linux、Python 3.10+ 和系统时区数据库。页面、中文论文精读、字体和公式渲染资源随仓库提供。打开工作台本身无需 npm、数据库服务或模型凭据。

```bash
git clone https://github.com/orbit-nomad/research-hub.git
cd research-hub
python3 server.py
```

打开 http://127.0.0.1:3000 。默认启动后立即同步，之后每 30 分钟更新新闻和截稿，每天北京时间 08:00 更新论文。若服务在预定时间关机，下次启动会补刷最新选单。使用 `python3 server.py --no-updates` 可仅浏览已有数据。初次启动可阅读仓库中带日期的已核验快照。

## 让 iPhone 和 GPU 服务器访问

将工作台运行在一台常开的机器上，用 HTTPS 域名反向代理到服务器的 `127.0.0.1:3000`。在 iPhone Safari 和电脑打开同一个 HTTPS 地址，使用用户名 `hub` 和设置的阅读密码。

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

### 在 iPhone 上安装 PWA

1. 在 Safari 打开工作台的 HTTPS 地址并登录。
2. 点“分享”，选择“添加到主屏幕”。如果看到“作为网页 App 打开”，将它打开，再点“添加”。
3. 点主屏幕上的 Research Hub 图标，即可进入独立窗口中的完整工作台。首次从图标启动时，系统可能再次要求登录。

联网时，iPhone 和 Mac 读取同一个后端。离线启动时会显示重连页面，实验日志、对话、API 密钥和论文数据仍由服务端提供。安装入口直接打开总览，普通网页可以继续使用横条入口。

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
| 论文雷达 | Embodied AI Radar 索引与已支持的 CCF A 主会官方节目单交叉核对 | 按 arXiv 首发顺序按设置的篇数取最近符合报告等级的论文，展示官方记录、PDF、十三节中文精读及公式 |

已有完整精读会复用。当天没有新入选论文时仍可阅读最近一期；符合条件的不足设定篇数时展示实际数量。新精读需要 Poppler 的 `pdftotext` 和一个已配置的 AI 提供方。在 AI 助手中选择精读服务后，对新论文和失败重试生效。部署账户需能访问 arXiv、会议官网与所选检索服务。生成失败的条目会显示状态，可单独重试。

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
