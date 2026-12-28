#!/usr/bin/env python3
"""Install this local skill for Pi, Codex, Cursor and DeepSeek Harness."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import sys
from typing import List, Optional, Sequence

# Import the shared path guards without creating caches inside the skill bundle.
sys.dont_write_bytecode = True
from init_project import (  # noqa: E402
    ConflictError,
    SKILL_ROOT,
    absolute_path,
    check_directory_chain,
    path_kind,
)


SKILL_NAME = "init-project"
AGENTS = ("pi", "codex", "cursor", "deepseek")


@dataclass(frozen=True)
class InstallAction:
    destination: Path
    operation: str


def destinations(home: Path, agents: Sequence[str], dsh_home: Path) -> List[Path]:
    roots = []
    if any(agent in agents for agent in ("pi", "codex", "deepseek")):
        roots.append(home / ".agents" / "skills")
    if "codex" in agents:
        roots.append(home / ".codex" / "skills")
    if "cursor" in agents:
        roots.append(home / ".cursor" / "skills")
    if "deepseek" in agents:
        roots.append(dsh_home / "skills")
    return list(dict.fromkeys(root / SKILL_NAME for root in roots))


def same_source_link(path: Path, source: Path) -> bool:
    if path_kind(path) != "symlink":
        return False
    try:
        return path.resolve(strict=True) == source
    except (OSError, RuntimeError):
        return False


def plan_install(
    source: Path,
    home: Path,
    agents: Sequence[str],
    mode: str = "symlink",
    dsh_home: Optional[Path] = None,
) -> List[InstallAction]:
    """Check every destination before creating any parent directories or links."""
    source = source.resolve(strict=True)
    if path_kind(source) != "directory" or path_kind(source / "SKILL.md") != "file":
        raise ConflictError(f"Skill 源码不完整：{source}")
    if mode not in ("symlink", "copy") or not agents or any(agent not in AGENTS for agent in agents):
        raise ValueError("无效的安装模式或 Agent 名称")

    paths = destinations(home, agents, dsh_home if dsh_home is not None else home / ".dsh")
    normalized = []
    for path in paths:
        check_directory_chain(path.parent, allow_missing=True)
        normalized.append(path.parent.resolve() / path.name)
    paths = list(dict.fromkeys(normalized))
    for path in paths:
        if path == source or source in path.parents or path in source.parents:
            raise ConflictError(f"安装目标与源码重叠：{path}")
        if any(other != path and other in path.parents for other in paths):
            raise ConflictError(f"安装目标相互嵌套：{path}")

    actions = []
    for path in paths:
        kind = path_kind(path)
        if mode == "symlink" and same_source_link(path, source):
            actions.append(InstallAction(path, "keep"))
        elif kind == "missing":
            actions.append(InstallAction(path, mode))
        else:
            raise ConflictError(
                f"安装冲突：{path} 已存在（{kind}），不会覆盖。"
                "请先检查旧入口，移到备份目录后再重试。"
            )
    return actions


def apply_install(action: InstallAction, source: Path) -> None:
    if action.operation == "keep":
        return
    parent = action.destination.parent
    check_directory_chain(parent, allow_missing=True)
    parent.mkdir(parents=True, exist_ok=True)
    check_directory_chain(parent)
    if action.operation == "symlink":
        action.destination.symlink_to(source, target_is_directory=True)
    elif action.operation == "copy":
        # Never follow any future resource links while copying the bundle.
        shutil.copytree(
            source,
            action.destination,
            symlinks=True,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
    else:
        raise ValueError(f"未知安装操作：{action.operation}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="安装本机 init-project Skill，不覆盖已有入口。")
    parser.add_argument("--agent", choices=AGENTS, action="append", help="仅安装指定 Agent；可重复指定，默认四端")
    parser.add_argument("--mode", choices=("symlink", "copy"), default="symlink", help="默认符号链接；copy 用于兼容兜底")
    parser.add_argument("--home", help="指定用户根目录以隔离安装测试，同时忽略环境变量 DSH_HOME")
    parser.add_argument("--dsh-home", help="覆盖 Harness 根目录；默认 DSH_HOME 或 ~/.dsh")
    parser.add_argument("--dry-run", action="store_true", help="仅预览安装位置，不写入")
    args = parser.parse_args(argv)
    try:
        home = absolute_path(args.home) if args.home is not None else Path.home()
        # An explicit fake HOME must not accidentally use a real DSH_HOME.
        dsh_value = args.dsh_home or (os.environ.get("DSH_HOME") if args.home is None else None)
        dsh_home = absolute_path(dsh_value) if dsh_value else home / ".dsh"
        actions = plan_install(SKILL_ROOT, home, args.agent or AGENTS, args.mode, dsh_home)
        print(f"{'安装预览' if args.dry_run else '安装'}：{SKILL_ROOT}")
        labels = {"keep": "保留同源链接", "symlink": "创建链接", "copy": "复制安装"}
        for action in actions:
            if not args.dry_run:
                apply_install(action, SKILL_ROOT)
            print(f"  {labels[action.operation]}：{action.destination}")
        if args.dry_run:
            print("预览完成，未写入任何内容。")
        else:
            print("完成。请重载 Skills 或新开 Agent 会话；未修改 Agent 配置。")
            if args.mode == "copy":
                print("复制模式不会随源码自动更新；更新前请先备份旧副本，再重新安装。")
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
