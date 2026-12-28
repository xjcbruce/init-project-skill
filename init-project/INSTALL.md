# Install init-project

**English** | [简体中文](INSTALL.zh-CN.md)

You need macOS or Linux and Python 3.9 or later. Run the following commands from the `init-project/` skill directory.

## Preview and install

The installer creates symbolic links to the current skill directory by default. Use `--dry-run` to preview the destination paths before installing.

```sh
python3 scripts/install.py --dry-run
python3 scripts/install.py
```

By default, the installer sets up entries for all four agents. To install for selected agents, pass `--agent` once for each agent.

| `--agent` | Installation paths |
| --- | --- |
| `pi` | `~/.agents/skills/init-project` |
| `codex` | `~/.agents/skills/init-project`, `~/.codex/skills/init-project` |
| `cursor` | `~/.cursor/skills/init-project` |
| `deepseek` | `~/.agents/skills/init-project`, `~/.dsh/skills/init-project` |

```sh
python3 scripts/install.py --agent pi --agent codex
```

- Use `--dsh-home` to set the DeepSeek Harness root. The installer checks `--dsh-home`, then `DSH_HOME`, then defaults to `~/.dsh`.
- Use `--home` to install under a test home directory. The Harness root then defaults to `.dsh` inside that directory. Use `--dsh-home` to set a different location.
- The installer reuses links that already point to the same skill directory. If another entry occupies the destination, check it and move it to a backup directory before running the installer again.

After installation, reload the skills list or start a new agent session. Select `init-project` in the target project directory to initialize it according to the rules in [SKILL.md](SKILL.md).

## Install a copy

If your agent cannot discover symbolic links, use `--mode copy` to install the skill as a regular directory. This example installs a copy for Cursor.

```sh
python3 scripts/install.py --agent cursor --mode copy
```

Copy mode requires an unused destination path. Before switching modes, confirm the existing entry belongs to this skill and move it to a backup directory outside the skill search paths.

## Update or uninstall

- **Update a symbolic link installation.** Update the source in place, then reload the skills list or start a new session. If the source directory has moved, back up the old link and run the installer from the new location.
- **Update a copy.** Move the old copy to a backup directory and reinstall with `--mode copy`.
- **Uninstall.** Find the entry in the table above, confirm it belongs to this skill, and move it to a backup directory. Then reload your agent. If you uninstall the skill for only some agents, check whether the others still use the shared entry at `~/.agents/skills/init-project`.
