# Zotero 的 WebDAV 导入

Zotero 自带的 WebDAV 文件同步负责附件。Research Hub 用一个单独的 WebDAV 收件目录传送 RIS 书目，再调用 Mac 上的 Zotero Desktop 导入接口。因此这条路径可以在未配置 Zotero Web API Key 时使用。已有官方 API 导入可在设置随时切回。[Zotero 官方同步说明](https://www.zotero.org/support/sync)

## 配置收件目录

在 WebDAV 服务内创建一个专用目录，例如 `https://dav.example.com/research-hub-inbox/`。Zotero 自己的附件目录通常名为 `zotero`，请单独保留。工作台服务账户需要在收件目录读列表和写文件，Mac 的同步程序只需要读取。

分别在工作台服务器和 Mac 的运行环境设置以下变量。下面命令使用 Bash。对于启用了 systemd 用户服务的服务器，将这些变量写入其受限权限环境文件，再重启服务。Mac 端也可以使用对收件目录有只读权限的同一服务账户或另一个账户。

```bash
export RESEARCH_HUB_WEBDAV_URL=https://dav.example.com/research-hub-inbox/
export RESEARCH_HUB_WEBDAV_USER=your-account
read -rsp 'WebDAV 密码: ' RESEARCH_HUB_WEBDAV_PASSWORD
echo
export RESEARCH_HUB_WEBDAV_PASSWORD
```

## 导入 Mac 文库

1. 在 Zotero Desktop 的「设置 → 高级」开启允许本机其他应用与 Zotero 通信的选项，并选中要导入的个人文库或收藏夹。开启该选项后如果本机接口仍不可用，重新启动 Zotero。
2. 从 Mac 的 Research Hub 仓库目录运行 `python3 scripts/zotero_webdav_sync.py --watch`。保留 Zotero 和这个命令运行，脚本每 60 秒检查一次。去掉 `--watch` 可执行一次。
3. 在工作台「设置 → Zotero」选择「WebDAV 收件箱」并验证启用。之后 Mac 或 iPhone 中点「存入 Zotero」，条目先进入收件箱，Mac 下一次同步时才写入文库。

多次提交同一 arXiv 编号使用同一个 RIS 文件。同步程序在导入前查找文库，避免重复创建。收件文件保留在 WebDAV 目录，便于手动重试或下载。导入结果显示在 Mac 同步程序的输出中。Mac 关闭时，论文留在待同步目录。使用官方 API 模式时无需保持 Mac 在线。
