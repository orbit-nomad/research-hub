# 每日论文精读

工作台启动时刷新一次，随后按北京时间每天 08:00 运行。单独触发可执行 `python3 papers/refresh.py`。用 `--discover-only` 仅核验选单，已有精读会保留。用 `--data-dir` 或 `RESEARCH_HUB_DATA_DIR` 选择持久化目录。

筛选从 [Embodied AI Radar 的公开索引](https://embodied-ai-radar.com/data/index.json) 获取 arXiv 编号和论文标题，对照 [CCF 第七版](https://www.ccf.org.cn/Academic_Evaluation/By_category/2026-03-31/870181.shtml) 及会议官网。自动节目单覆盖近三届年份范围内的 AAAI、ACL、CVPR、ICCV、ICLR、ICML、NeurIPS；主会报告标签和奖项的公布方式随会议而异。ACL 使用正式长文奖项，AAAI 查主会口头报告和论文奖，其他来源查可识别的主会 Spotlight、Highlight、Oral 或论文奖。另核对图形学与多媒体方向的 ACM MM 2025 最佳论文、2026 主会最佳与杰出论文名单。各来源覆盖范围以官网已经公布且可解析的记录为准。

对规范化标题作精确匹配，跳过同名歧义。按 arXiv 首发顺序选取最新五篇，每项保留正式展示记录。相同选单可连续出现，新稿在会议公布展示等级后才可能入选。官网覆盖和发布时间都会影响选单；它代表当前已核验来源内的最近五篇。

新论文下载 PDF，由 Poppler 提取全文，再由登录的 Codex CLI 在临时目录阅读论文并开启网页搜索。生成器检查搜索事件、十三个编号章节及来源链接之后才发布。设置方法为安装 `pdftotext` 和支持 `codex --search exec --json` 的 Codex CLI，并在运行服务器的账户下执行 `codex login`。每篇生成允许最多 30 分钟。阅读、公式渲染和已生成文章的复用由工作台本身完成。[精读提示词](prompt.md)

`seed.json` 是首次核验的完整选单和中文精读。后续结果写入运行时数据目录的 `papers.json`，程序通过文件锁避免同机并发，按篇发布进度，缓存已写完的精读。若 Radar 获取失败，保留上一期；若 Codex 失败，则在对应论文标记原因，下一次刷新重试。
