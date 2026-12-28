# init-project

**English** | [简体中文](README.zh-CN.md)

`init-project` is an Agent Skill for setting up a project folder. You can invoke it from an agent or run it directly as a Python script. It supports macOS and Linux and uses the Python 3.9+ standard library.

The skill fills in the following structure in an existing directory. It preserves any existing `AGENTS.md` and folder contents, and adds the `/_deprecated/` and `/_tmp/` rules to `.gitignore` as needed. Repeated runs keep a single copy of each rule added by the skill.

```text
project/
├── _deprecated/
├── _prompt/
├── _tmp/
├── apps/
├── docs/
├── AGENTS.md
└── .gitignore
```

## Install for an agent

Run these commands from the repository root to preview and install the skill for Codex.

```sh
python3 init-project/scripts/install.py --agent codex --dry-run
python3 init-project/scripts/install.py --agent codex
```

After installation, open a new agent session in the target project directory, select `init-project`, and send this prompt.

> Initialize the current directory as a project folder.

The installer also supports Pi, Cursor, and DeepSeek Harness. For installation paths, copy mode, updates, and removal, see the [installation guide in Simplified Chinese](init-project/INSTALL.md).

## Run from the terminal

Replace `/path/to/project` with an existing directory. Use `--dry-run` to preview the changes. If you omit `--target`, the script uses the current working directory.

```sh
python3 init-project/scripts/init_project.py --target "/path/to/project" --dry-run
python3 init-project/scripts/init_project.py --target "/path/to/project"
```

## Run the tests

Run `unittest` from the repository root.

```sh
python3 -B -m unittest discover -s init-project/tests -v
```

The tests use temporary project and home directories and compare the generated `AGENTS.md` with the [bundled template](init-project/templates/AGENTS.md). When Git is installed, the suite also checks the ignore rules with `git check-ignore`.

## License

This project is licensed under the [MIT License](LICENSE).
