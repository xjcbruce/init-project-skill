#!/usr/bin/env python3
"""Safely add the user's minimal project structure, using only the standard library."""

import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import stat
import sys
from typing import List, Optional


DIRECTORIES = ("_deprecated", "_prompt", "_tmp", "apps", "docs")
IGNORE_RULES = (b"/_deprecated/", b"/_tmp/")
IGNORE_COMMENT = b"# init-project: local workspace files"
SKILL_ROOT = Path(__file__).resolve().parent.parent


class ConflictError(ValueError):
    """An existing path cannot safely be used by the requested operation."""


def path_kind(path: Path) -> str:
    """Inspect the entry itself without following symbolic links, including broken ones."""
    try:
        mode = path.lstat().st_mode
    except FileNotFoundError:
        return "missing"
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISDIR(mode):
        return "directory"
    if stat.S_ISREG(mode):
        return "file"
    return "special"


def absolute_path(value: str) -> Path:
    """Keep symlink components visible until validation (do not call resolve here)."""
    path = Path(value).expanduser()
    return path if path.is_absolute() else Path.cwd() / path


def check_directory_chain(path: Path, allow_missing: bool = False) -> None:
    """Reject symlinks and non-directories anywhere along a directory path."""
    for component in reversed((path, *path.parents)):
        kind = path_kind(component)
        if kind == "directory" or (allow_missing and kind == "missing"):
            continue
        if kind == "missing":
            raise ConflictError(f"目标目录不存在：{component}")
        raise ConflictError(f"路径冲突：{component} 必须是普通目录，不能是 {kind}")


def ignore_appendix(content: bytes) -> bytes:
    """Add only rules missing from the final safe suffix, after any negations.

    This deliberately does not try to interpret arbitrary gitignore syntax. A
    suffix containing only our positive root rules, comments and empty lines is
    sufficient; earlier patterns cannot override it. Original bytes are retained.
    """
    final_rules = set()
    for line in reversed(content.splitlines()):
        if not line.strip() or line.startswith(b"#"):
            continue
        if line in IGNORE_RULES:
            final_rules.add(line)
        else:
            break
    missing = [rule for rule in IGNORE_RULES if rule not in final_rules]
    if not missing:
        return b""
    newline = b"\r\n" if b"\r\n" in content else b"\n"
    separator = newline if content and not content.endswith(b"\n") else b""
    return separator + newline.join((IGNORE_COMMENT, *missing)) + newline


@dataclass(frozen=True)
class Action:
    operation: str
    path: Path
    content: bytes = b""


def plan_project(target: Path) -> List[Action]:
    """Preflight every operated entry before producing any filesystem changes."""
    check_directory_chain(target)
    actions = []
    for name in DIRECTORIES:
        path = target / name
        kind = path_kind(path)
        if kind not in ("missing", "directory"):
            raise ConflictError(f"路径冲突：{path} 必须是普通目录，不能是 {kind}")
        actions.append(Action("mkdir" if kind == "missing" else "keep", path))

    # Check both root files before reading a template or the user's gitignore.
    for name in ("AGENTS.md", ".gitignore"):
        path = target / name
        kind = path_kind(path)
        if kind not in ("missing", "file"):
            raise ConflictError(f"路径冲突：{path} 必须是普通文件，不能是 {kind}")

    agents = target / "AGENTS.md"
    if path_kind(agents) == "missing":
        template = (SKILL_ROOT / "templates" / "AGENTS.md").read_bytes()
        actions.append(Action("create", agents, template))
    else:
        # Never read or merge existing instructions.
        actions.append(Action("keep", agents))

    gitignore = target / ".gitignore"
    if path_kind(gitignore) == "missing":
        actions.append(Action("create", gitignore, ignore_appendix(b"")))
    else:
        appendix = ignore_appendix(gitignore.read_bytes())
        actions.append(Action("append" if appendix else "keep", gitignore, appendix))
    return actions


def apply_action(action: Action) -> None:
    if action.operation == "keep":
        return
    # Recheck parent components immediately before each write as well.
    check_directory_chain(action.path.parent)
    if action.operation == "mkdir":
        action.path.mkdir()
    elif action.operation == "create":
        # Exclusive creation also refuses a concurrently-created file or link.
        with action.path.open("xb") as handle:
            handle.write(action.content)
    elif action.operation == "append":
        if path_kind(action.path) != "file":
            raise ConflictError(f"路径冲突：{action.path} 已不再是普通文件")
        flags = os.O_WRONLY | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        with os.fdopen(os.open(action.path, flags), "ab") as handle:
            if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
                raise ConflictError(f"路径冲突：{action.path} 不是普通文件")
            handle.write(action.content)
    else:
        raise ValueError(f"未知操作：{action.operation}")


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="补齐工程目录，不覆盖已有文件，不初始化 Git。")
    parser.add_argument("--target", default=".", help="已存在的工程目录，默认当前目录")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不写入任何文件")
    args = parser.parse_args(argv)
    try:
        target = absolute_path(args.target)
        actions = plan_project(target)
        print(f"{'预览' if args.dry_run else '初始化'}：{target}")
        labels = {"mkdir": "创建目录", "create": "创建文件", "append": "补充规则", "keep": "保留"}
        for action in actions:
            if not args.dry_run:
                apply_action(action)
            note = "（原样保留，未合并）" if action.operation == "keep" and action.path.name == "AGENTS.md" else ""
            print(f"  {labels[action.operation]}：{action.path.name}{note}")
        print("预览完成，未写入任何内容。" if args.dry_run else "完成。未执行 git init，未改动已有目录内容。")
        return 0
    except (OSError, ValueError) as error:
        print(f"错误：{error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
