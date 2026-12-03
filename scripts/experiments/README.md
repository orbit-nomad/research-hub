# 实验与 GPU 监控

在每台运行实验的 Linux GPU 主机上检出本仓库。包装器使用 Python 3.9+ 标准库。在工作台服务器设置 `RESEARCH_HUB_AGENT_TOKEN`，在 GPU 主机通过环境变量配置同一令牌。可用 `python3 -c "import secrets; print(secrets.token_urlsafe(32))"` 生成令牌。令牌允许上报实验数据，应保存在受限的环境配置中。

```bash
export RESEARCH_HUB_URL=https://hub.example.com
export RESEARCH_HUB_HOST=lab-a100-01
read -rsp 'Agent token: ' RESEARCH_HUB_AGENT_TOKEN
export RESEARCH_HUB_AGENT_TOKEN
```

本机开发时可使用 `http://127.0.0.1:端口`。在 GPU 主机访问远程工作台需要 HTTPS。同名主机共用同一张 GPU 卡片，多机使用不同的 `RESEARCH_HUB_HOST`。默认值为系统 hostname。

## 启动实验

在原来的命令前加包装器。它创建运行 ID，合并并上报标准输出与标准错误，同时保留本地终端输出并传回训练进程的退出码。

```bash
python3 -m scripts.experiments.agent run --name baseline -- python3 -u train.py
```

将这条命令放入现有训练脚本或 Slurm 作业，每次作业都会自动注册。工作目录在别处时，把仓库绝对路径加到 `PYTHONPATH`。命令的参数按原样传递。训练程序可在任意时刻输出进度，范围为 0 至 100。

```python
print(f"RESEARCH_HUB_PROGRESS={100 * step / total_steps:.2f}", flush=True)
```

默认 tqdm 形如 `50%|█████` 的输出也可识别。缺少总步数时进度显示为空。建议 Python 使用 `-u` 或主动 flush，确保日志及时出现。单个运行可查询最近 20,000 行，工作台概览提供最近 100 个运行。

## GPU 和断线恢复

包装器每 12 秒调用一次 `nvidia-smi`，采集每张卡的利用率、显存和温度。CPU 实验同样可以记录日志。要在机器空闲时也上报 GPU，在该机器长期运行下列命令，可用已有的进程管理器托管。

```bash
python3 -m scripts.experiments.agent monitor
```

90 秒没有更新时，主机会显示离线，尚未结束的实验标记为失联。GPU 数据按采样时间更新。系统不会依据失联推断实验的退出码。

每个实验先将事件写到本机 SQLite 队列。网络恢复后，活动包装器按顺序重试，服务端按运行 ID 与序号去重。实验退出时若仍有未送达的事件，运行以下命令完成续传。

```bash
python3 -m scripts.experiments.agent sync
```

队列默认位于 `~/.local/state/research-hub/spool`，可用 `RESEARCH_HUB_SPOOL` 修改。新建队列会记录工作台地址。切换服务器后，旧队列会留在本机，切回原来的 `RESEARCH_HUB_URL` 后可继续补传。升级前创建的队列按当前配置的地址补传。服务端状态位于 `RESEARCH_HUB_DATA_DIR/experiments.sqlite3`，工作台进程需有写权限。日志可能包含训练数据或凭据，面板读取权限应由工作台统一控制，训练程序应在输出前清理敏感内容。

## API

| 请求 | 数据 |
| --- | --- |
| `GET /api/experiments` | `runs` 和 `hosts` 数组。运行状态为 `running`、`stale`、`succeeded`、`failed` 或 `interrupted` |
| `GET /api/experiments/{id}/logs?after=0` | 最多 500 条按序排列的 `{seq,text}`，将响应的 `next` 作为下次 `after` |
| `POST /api/experiments/events` | 包装器内部接口，携带 Bearer 令牌，按批上报 |
| `POST /api/experiments/host` | 主机监控内部接口，携带 Bearer 令牌 |

时间为 UTC ISO 8601，显存单位 MiB，温度单位摄氏度。浏览器与 iPhone 从同一个部署地址读取同一个服务端数据库。
