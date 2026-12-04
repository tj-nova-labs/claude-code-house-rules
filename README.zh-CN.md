<p align="center"><img src="docs/header.png" alt="claude-code-house-rules" width="100%"></p>

<p align="center"><b>只用 Python 标准库的 Claude Code 钩子：拦下会把会话挂死的 Bash 命令，让 MEMORY.md 始终留在 Claude Code 实际加载的范围内，规则只在话题需要时注入，坏图卡死的会话记录能修复。</b></p>

<p align="center"><a href="https://github.com/tj-nova-labs/claude-code-house-rules/actions/workflows/ci.yml"><img src="https://github.com/tj-nova-labs/claude-code-house-rules/actions/workflows/ci.yml/badge.svg" alt="CI"></a></p>

## 上手

```bash
git clone https://github.com/tj-nova-labs/claude-code-house-rules && cd claude-code-house-rules
python3 tools/try_hook.py no_hang_guard "tail -f /var/log/app.log"   # 不开 Claude Code 也能看钩子怎么判
./install.sh --dry-run                                               # 先看会复制什么、合并什么
./install.sh --settings                                              # 安装；会先备份 ~/.claude/settings.json
```

<p align="center"><img src="docs/demo.gif" alt="演示" width="100%"></p>

## 钩子
| 钩子 | 事件 | 干什么 |
|---|---|---|
| `no_hang_guard.py` | Bash 执行前 | 拦下前台永不返回的命令（`tail -f`、`watch`、`logs -f`、死循环、长 sleep、不带超时的 ssh），并告诉它该怎么改 |
| `memory_nest.py` | 收尾 | Claude Code 只加载 MEMORY.md 前 200 行或 25KB；快到线时把指定标题下最老的条目挪到 MEMORY-2.md，先备份 |
| `memory_recall.py` | 用户发话 | 话题碰到第二册里的记忆，把那几行带回来（支持中文） |
| `rule_router.py` | 开会话、用户发话 | 一份 RULES.md，只推与话题相关的小节，每会话一次；`--test` 量出命中、漏推、误推 |
| `once.py` | 套在任何钩子外 | 同一段注入一个会话只进一次；系统通知类消息不触发；压缩后重送一次 |
| `regex_guard.py` | Bash 执行前 | 长行上会灾难性回溯、或管道后没有自己超时的 grep，先提醒 |
| `write_verify.py` | Bash 执行后 | `>`、`>>`、`tee` 写的文件到底在不在、是不是空的 |
| `language_guard.py` | 收尾 | 最后一条回复不是你设定的语言（中、日、韩、俄、英……）就要求重写一次 |

每次调用中位 12–13 毫秒（Apple Silicon、Python 3.9 实测，含解释器启动），不联网。

## 测试
`python3 tests/run_tests.py`：42 个好例子、坏例子，按 Claude Code 实际发送的 JSON 喂给每个钩子。

## 许可
MIT。
