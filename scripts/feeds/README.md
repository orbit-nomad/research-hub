# 科技新闻和会议截稿

在仓库根目录运行 `python -m scripts.feeds.sync` 更新两个 JSON 快照。可以单独执行 `python -m scripts.feeds.sync news` 或 `python -m scripts.feeds.sync deadlines`。支持 Python 3.10 及以上版本，时区换算使用系统 tzdata。通过 `--data-dir /path/to/data` 指定服务端读取的数据目录，或设置 `FEEDS_DATA_DIR`。

| 数据 | 采集方式 | 工作台提供的内容 |
| --- | --- | --- |
| 机器之心 | [Wechat-Scholar 公众号 RSS](https://raw.githubusercontent.com/osnsyc/Wechat-Scholar/main/channels/gh_dbc0a5474692.xml)，公众号 ID 为 gh_dbc0a5474692 | 标题、发布时间、简要摘录和微信公众号原文链接 |
| 在花科技圈 | [Telegram 公开频道](https://t.me/s/zaihuapd)，解析每条消息的独立链接和 Telegram 时间戳 | 最近的文字帖和带文字说明的媒体帖 |
| CCF A 截稿 | [CCFDDL 数据集](https://ccfddl.com/conference/allconf.json)，筛选 `rank.ccf == A` 并读取未来定稿提交时间 | 会议、轮次、方向、论文及摘要截止时间、原始时区和会议官网 |

手机和电脑都从同一台工作台服务器获取快照。公开内容采集无需使用个人微信或 Telegram 登录。使用其他机器之心 RSS 2.0 中继时，设置服务器环境变量 `JIQIZHIXIN_RSS_URL`。中继应提供名为“机器之心”的频道、带时区的 `pubDate` 和微信原文链接。

每个新闻源保留最近 80 条元数据。网络出错或页面结构改变时，已有条目和最近成功的 `updated_at` 会保留，`checked_at` 记录实际尝试时间，状态变为 `stale`。没有缓存且抓取失败时状态为 `error`。任一来源失败会使 CLI 返回非零状态，其他源独立更新。程序通过重命名临时文件原子替换各自的快照，页面可在同步过程中继续读取。

`seed/` 随仓库提供采集时的快照，时间可在各文件的 `updated_at` 查看。会议数据采用上游 [MIT 许可](seed/CCFDDL-LICENSE.txt)。每条截止时间都保留会议官网链接，可在那里核对官方变更。
