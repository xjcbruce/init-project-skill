# 安装 init-project

[English](INSTALL.md) | **简体中文**

需要 macOS 或 Linux，以及 Python 3.9 或更新版本。以下命令在 `init-project/` 技能目录内运行。

## 预览和安装

默认安装为符号链接，指向当前技能目录。先用 `--dry-run` 检查目标位置，再执行安装。

```sh
python3 scripts/install.py --dry-run
python3 scripts/install.py
```

默认会为四个 Agent 准备以下入口。只需要其中一部分时，用 `--agent` 指定，可以重复传入这个选项。

| `--agent` | 安装入口 |
| --- | --- |
| `pi` | `~/.agents/skills/init-project` |
| `codex` | `~/.agents/skills/init-project`、`~/.codex/skills/init-project` |
| `cursor` | `~/.cursor/skills/init-project` |
| `deepseek` | `~/.agents/skills/init-project`、`~/.dsh/skills/init-project` |

```sh
python3 scripts/install.py --agent pi --agent codex
```

- DeepSeek Harness 可用 `--dsh-home` 指定根目录。未指定时，安装器读取 `DSH_HOME`，默认使用 `~/.dsh`。
- 可用 `--home` 指定测试用的用户目录。此模式下，Harness 根目录也位于该目录内，除非显式传入 `--dsh-home`。
- 指向同一份源码的现有链接会原样保留。遇到被占用的入口，先核对并备份旧入口，再重新安装。

安装后刷新 Skills 列表或打开新的 Agent 会话，确认可以选择 `init-project`。在目标工程目录中调用该技能，即可按 [SKILL.md](SKILL.md) 的规则初始化。

## 复制安装

如果 Agent 没有识别符号链接，可以用 `--mode copy` 安装为普通目录。以下命令只安装到 Cursor 的入口。

```sh
python3 scripts/install.py --agent cursor --mode copy
```

切换到复制模式前，先确认原来的入口属于此技能，然后把该入口移到技能搜索路径以外的备份目录。复制安装要求目标路径空缺。

## 更新与卸载

- **更新符号链接版。** 更新原位置的源码后，刷新 Skills 或打开新会话。若移动了源码目录，先备份旧链接，再从新位置安装。
- **更新复制版。** 把旧副本移到备份目录，然后用 `--mode copy` 重新安装。
- **卸载。** 按上表定位需要移除的入口，确认它属于此技能后移到备份目录，再刷新 Agent。若只卸载部分 Agent，请确认其他 Agent 是否仍使用 `~/.agents/skills/init-project` 这个共享入口。
