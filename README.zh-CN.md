# init-project

[English](README.md) | **简体中文**

`init-project` 是一个用于初始化工程目录的 Agent Skill，也可以作为 Python 脚本直接运行。它适用于 macOS 和 Linux，使用 Python 3.9 或更新版本的标准库。

技能会在已有目录中补齐以下结构。已有的 `AGENTS.md` 和各目录中的文件会原样保留，`.gitignore` 会补齐 `/_deprecated/` 和 `/_tmp/` 规则。重复执行不会重复写入规则。

```text
工程目录/
├── _deprecated/
├── _prompt/
├── _tmp/
├── apps/
├── docs/
├── AGENTS.md
└── .gitignore
```

## 安装到 Agent

在仓库根目录运行以下命令。以 Codex 为例，先预览安装路径，再创建安装入口。

```sh
python3 init-project/scripts/install.py --agent codex --dry-run
python3 init-project/scripts/install.py --agent codex
```

安装后，在目标工程目录中打开新的 Agent 会话，选用 `init-project`，并发送这条指令。

> 帮我在当前文件夹初始化一个工程。

安装器也支持 Pi、Cursor 和 DeepSeek Harness。各端路径、复制安装、更新和卸载步骤见 [安装说明](init-project/INSTALL.zh-CN.md)。

## 在终端使用

将 `/path/to/project` 换成一个已存在的目录。第一条命令预览改动，第二条执行初始化。省略 `--target` 时使用当前工作目录。

```sh
python3 init-project/scripts/init_project.py --target "/path/to/project" --dry-run
python3 init-project/scripts/init_project.py --target "/path/to/project"
```

## 运行测试

在仓库根目录用 `unittest` 运行测试。

```sh
python3 -B -m unittest discover -s init-project/tests -v
```

测试用临时目录模拟目标工程和安装用户目录，并校验生成的 `AGENTS.md` 与[技能内的模板](init-project/templates/AGENTS.md)一致。安装 Git 后，测试还会用 `git check-ignore` 验证忽略规则。

## 许可证

本项目采用 [MIT 许可证](LICENSE)。
