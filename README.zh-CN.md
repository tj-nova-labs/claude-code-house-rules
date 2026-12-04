<p align="center"><img src="docs/hero.png" alt="claude-code-house-rules" width="100%"></p>

# claude-code-house-rules · Claude Code 家规套件

**给每天开很多个 Claude Code 会话的人用的一套「家规」钩子。** 只用 Python 标准库，每一条都来自真实翻车：一条不返回的命令把会话冻住好几个小时；记忆条目悄悄掉出 Claude Code 实际加载的范围；规则太长根本没被读到；一张坏截图让整个会话永久报错。

<p align="center"><img src="docs/demo.gif" alt="claude-code-house-rules demo" width="100%"></p>


| 组件 | 挂在哪个事件 | 干什么 |
|---|---|---|
| `rule_router.py` | 开会话、用户发话 | 只维护**一份** `RULES.md`，按这句话的话题只推相关小节，每节每个会话只推一次；`--test` 能量出触发词的命中、漏推、误推 |
| `once.py` | 套在任何钩子外面 | 注入的每段话一个会话只进一次，几个钩子重复说也只算一次；系统通知类消息不触发；上下文压缩后重送一次；拦截的退出码原样放行 |
| `memory_nest.py` | 收尾 | Claude Code 只加载 `MEMORY.md` 前 200 行或 25KB。快到线时把「Recently added」里最老的条目挪到 `MEMORY-2.md`，先备份 |
| `memory_recall.py` | 用户发话 | 话题碰到第二册里的记忆时，把那几行带回来（支持中文二元切词），每会话一次 |
| `no_hang_guard.py` | Bash 执行前 | 拦下前台永不返回的命令：死循环、没上限的轮询、`tail -f`、`watch`、`logs -f`、长 `sleep`、不带超时的 ssh，并给出改法；特殊情况加放行标记，会记档 |
| `regex_guard.py` | Bash 执行前 | 长行上会灾难性回溯、或管道后面没有自己超时的 grep，先提醒 |
| `write_verify.py` | Bash 执行后 | 命令里 `>`、`>>`、`tee` 写的文件，到底在不在、是不是空的——不管命令自己打印了什么 |
| `language_guard.py` | 收尾 | 最后一条回复不是你设定的语言（中、日、韩、俄、英……），要求重写一次，不会死循环 |
| `tools/transcript_repair.py` | 手动 | 坏图卡死的会话：从会话记录里去掉图片数据和错误卡片，逐行校验 JSON，先留备份 |
| `tools/todo.py` | 手动 / 任何会话 | 跨会话的待办收件箱：谁都能记一条（带用户原话），不叫醒任何人，加文件锁 |

## 五步上手

```bash
git clone https://github.com/tj-nova-labs/claude-code-house-rules
cd claude-code-house-rules
python3 tests/run_tests.py          # 42 项好例子、坏例子回归测试
./install.sh --settings             # 装到 ~/.claude/house-rules，并把钩子合并进 ~/.claude/settings.json（留备份）
$EDITOR ~/.claude/house-rules/RULES.md ~/.claude/house-rules/config.json
```

开个新会话，用 `/hooks` 看是否已挂上。想手动挑着装，照 [examples/settings.json](examples/settings.json) 抄需要的那几个即可，每个钩子互相独立。

## 写规则

```markdown
## 部署
<!-- triggers: 部署|上线|发布|回滚|deploy -->
- 只用 scripts/deploy.sh 部署，它会留回滚点。
```

触发词是不分大小写的正则；`@session-start` 的小节开会话时推，压缩后再推一次。上线前拿真实说法测一遍触发词：`rule_router.py --test 我的说法.json RULES.md`。

## 语言守卫设成中文

`config.json` 里写 `"language": {"code": "zh"}`。按「汉字 1 份、外文单词 2 份」算比例，代码块、命令、路径、网址不算，所以中文里夹技术词不会误拦。

## 要求

Python 3.9+，macOS 或 Linux（用到 `fcntl`，Windows 请用 WSL），不需要装第三方包。

## 许可

MIT。
