---
name: init-project
description: 按用户习惯安全初始化工程目录，补齐 _deprecated、_prompt、_tmp、apps、docs、AGENTS.md 和 .gitignore，不覆盖已有文件。用户说“帮我在当前文件夹初始化一个工程”“初始化工程文件夹”“建立项目初始结构”或 initialize a project folder 时使用。不用于生成应用代码或安装依赖。
compatibility: Requires Python 3.9+ on macOS or Linux. No third-party packages or network access required.
license: MIT
---

# 初始化工程目录

## 执行步骤

1. 确定用户希望初始化的**已存在目录**。默认是用户当前工作目录，不是本 Skill 的安装目录或源码目录。没有明确目标且无法判断工作目录时，先询问用户。
2. 将 `scripts/init_project.py` 相对**本 SKILL.md 所在目录**解析为绝对路径。不要为了执行脚本而切换到 Skill 目录。
3. 使用工具执行下列命令，将两个占位符替换为实际绝对路径，并正确引用含空格或中文的路径：

   ```bash
   python3 "<skill目录>/scripts/init_project.py" --target "<用户工程目录>"
   ```

   用户只要求预览时，添加 `--dry-run`，不执行实际初始化。
4. 根据脚本输出简要报告创建、保留、更新或冲突。失败时不要绕过检查，不要改用强制覆盖命令。

## 固定结构和规则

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

- 目录名称全部使用上述小写写法。
- 新建的 `AGENTS.md` 来自 [templates/AGENTS.md](templates/AGENTS.md)，包含用户约定的四条通用原则。
- 已有普通 `AGENTS.md` 原样保留并提示，不自动合并或覆盖。
- `.gitignore` 只在末尾补齐有效的 `/_deprecated/` 和 `/_tmp/` 规则，保留原有内容；重复执行不重复补充。
- 不读取或修改 `_prompt/`、`_deprecated/` 中的内容；不改动既有代码和文档。
- 路径类型冲突或符号链接会使脚本拒绝执行，需用户处理后重试。
- 不执行 `git init`、提交、取消跟踪、依赖安装或代码框架生成。`.gitignore` 不会自动取消已跟踪的文件。

## 边界

本 Skill 只初始化指定的工程目录，不执行 `scripts/install.py`，不修改全局 Skills 安装。安装、更新和卸载步骤见 [安装说明](INSTALL.zh-CN.md)。
