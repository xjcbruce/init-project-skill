"""Project initialization tests using isolated temporary directories."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
import init_project as initializer  # noqa: E402


def snapshot(root):
    result = {}
    for path in root.rglob("*"):
        name = str(path.relative_to(root))
        if path.is_symlink():
            result[name] = ("symlink", os.readlink(path))
        elif path.is_file():
            result[name] = ("file", path.read_bytes(), path.stat().st_mtime_ns)
        elif path.is_dir():
            result[name] = ("directory",)
        else:
            result[name] = ("special",)
    return result


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="init-project-test-")
        self.addCleanup(temporary.cleanup)
        # The initializer rejects symlinked path components such as /var on macOS.
        self.root = Path(temporary.name).resolve()
        self.project = self.root / "中文 工程"
        self.project.mkdir()
        self.home = self.root / "fake-home"
        self.home.mkdir()
        self.env = dict(os.environ, HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")

    def cli(self, *args, cwd=None):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "init_project.py"), *map(str, args)],
            cwd=cwd or self.project,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=15,
        )

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_project_and_exact_template(self):
        self.assert_success(self.cli())
        self.assertEqual(
            {path.name for path in self.project.iterdir()},
            {*initializer.DIRECTORIES, "AGENTS.md", ".gitignore"},
        )
        for name in initializer.DIRECTORIES:
            self.assertTrue((self.project / name).is_dir())
        self.assertEqual((self.project / "AGENTS.md").read_bytes(), (SKILL / "templates/AGENTS.md").read_bytes())
        self.assertFalse((self.project / ".git").exists())

    def test_repeat_is_byte_and_timestamp_stable(self):
        self.assert_success(self.cli())
        before = snapshot(self.project)
        self.assert_success(self.cli())
        self.assertEqual(snapshot(self.project), before)
        content = (self.project / ".gitignore").read_bytes()
        for rule in initializer.IGNORE_RULES:
            self.assertEqual(content.splitlines().count(rule), 1)

    def test_existing_instructions_and_directory_contents_are_preserved(self):
        agents = self.project / "AGENTS.md"
        agents.write_bytes(b"# My own rules\nDo not merge.\n")
        sentinels = []
        for name in initializer.DIRECTORIES:
            folder = self.project / name
            folder.mkdir()
            sentinel = folder / "existing.txt"
            sentinel.write_bytes(f"existing content: {name}".encode())
            sentinels.append(sentinel)
        before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in (agents, *sentinels)}
        result = self.cli()
        self.assert_success(result)
        self.assertIn("原样保留，未合并", result.stdout)
        for path, expected in before.items():
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), expected)

    def test_planning_never_enumerates_existing_directories(self):
        for name in initializer.DIRECTORIES:
            (self.project / name).mkdir()
        with mock.patch.object(Path, "iterdir", side_effect=AssertionError("must not enumerate")):
            actions = initializer.plan_project(self.project)
        self.assertEqual(len(actions), 7)

    def test_explicit_target_does_not_initialize_caller_directory(self):
        result = self.cli("--target", self.project, cwd=self.root)
        self.assert_success(result)
        self.assertTrue((self.project / "AGENTS.md").exists())
        self.assertFalse((self.root / "AGENTS.md").exists())

    def test_dry_run_does_not_write(self):
        (self.project / ".gitignore").write_bytes(b"custom/")
        before = snapshot(self.project)
        result = self.cli("--dry-run")
        self.assert_success(result)
        self.assertIn("未写入", result.stdout)
        self.assertEqual(snapshot(self.project), before)

    def test_missing_target_is_not_created(self):
        target = self.root / "missing"
        result = self.cli("--target", target)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(target.exists())
        self.assertEqual(snapshot(self.project), {})

    def test_file_target_is_rejected(self):
        target = self.root / "file"
        target.write_bytes(b"keep")
        result = self.cli("--target", target)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(target.read_bytes(), b"keep")

    def test_type_conflicts_are_detected_before_any_writes(self):
        cases = [(name, "file") for name in initializer.DIRECTORIES]
        cases += [("AGENTS.md", "directory"), (".gitignore", "directory")]
        for index, (name, kind) in enumerate(cases):
            with self.subTest(name=name):
                project = self.root / f"conflict-{index}"
                project.mkdir()
                path = project / name
                if kind == "file":
                    path.write_bytes(b"untouched")
                else:
                    path.mkdir()
                before = snapshot(project)
                result = self.cli("--target", project)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("冲突", result.stderr)
                self.assertEqual(snapshot(project), before)

    def test_operated_symlinks_and_broken_links_are_rejected(self):
        external = self.root / "external"
        external.mkdir()
        sentinel = external / "instructions"
        sentinel.write_bytes(b"outside unchanged")
        for index, name in enumerate((*initializer.DIRECTORIES, "AGENTS.md", ".gitignore")):
            for broken in (False, True):
                with self.subTest(name=name, broken=broken):
                    project = self.root / f"link-{index}-{broken}"
                    project.mkdir()
                    destination = self.root / "absent" if broken else (external if name in initializer.DIRECTORIES else sentinel)
                    (project / name).symlink_to(destination, target_is_directory=name in initializer.DIRECTORIES)
                    before = snapshot(project)
                    result = self.cli("--target", project)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(snapshot(project), before)
        self.assertEqual(sentinel.read_bytes(), b"outside unchanged")

    def test_target_and_ancestor_symlinks_are_rejected(self):
        alias = self.root / "alias"
        alias.symlink_to(self.project, target_is_directory=True)
        (self.project / "child").mkdir()
        for target in (alias, alias / "child"):
            with self.subTest(target=target):
                before = snapshot(self.project)
                self.assertNotEqual(self.cli("--target", target).returncode, 0)
                self.assertEqual(snapshot(self.project), before)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires POSIX FIFOs")
    def test_special_rule_file_is_rejected_without_reading(self):
        os.mkfifo(self.project / ".gitignore")
        before = snapshot(self.project)
        result = self.cli()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(snapshot(self.project), before)

    def test_gitignore_preserves_bytes_and_missing_final_newline(self):
        original = b"# user rules\r\ncache/\r\nopaque-\xff"
        (self.project / ".gitignore").write_bytes(original)
        self.assert_success(self.cli())
        content = (self.project / ".gitignore").read_bytes()
        self.assertTrue(content.startswith(original + b"\r\n"))
        self.assertIn(b"/_tmp/\r\n", content)
        before = snapshot(self.project)
        self.assert_success(self.cli())
        self.assertEqual(snapshot(self.project), before)

    def test_safe_existing_rules_in_either_order_are_unchanged(self):
        examples = (
            b"custom/\n/_deprecated/\n/_tmp/\n",
            b"/_tmp/\n# comment\n/_deprecated/\n\n",
            b"/_tmp/\r\n/_deprecated/\r\n",
        )
        for content in examples:
            with self.subTest(content=content):
                self.assertEqual(initializer.ignore_appendix(content), b"")

    def test_only_missing_suffix_rule_is_appended(self):
        content = b"custom/\n/_tmp/\n"
        result = content + initializer.ignore_appendix(content)
        self.assertEqual(result.splitlines().count(b"/_tmp/"), 1)
        self.assertEqual(result.splitlines().count(b"/_deprecated/"), 1)
        self.assertEqual(initializer.ignore_appendix(result), b"")

    @unittest.skipUnless(shutil.which("git"), "git is needed to verify effective ignore semantics")
    def test_negations_are_overridden_and_only_intended_directories_are_ignored(self):
        original = b"cache/\n/_tmp/\n/_deprecated/\n!/_tmp/\n!/_tmp/**\n!/_deprecated/\n!/_deprecated/**\n"
        (self.project / ".gitignore").write_bytes(original)
        self.assert_success(self.cli())
        self.assertTrue((self.project / ".gitignore").read_bytes().startswith(original))
        before = snapshot(self.project)
        self.assert_success(self.cli())
        self.assertEqual(snapshot(self.project), before)
        env = dict(self.env, GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run(["git", "init", "--quiet", "--template="], cwd=self.project, env=env, check=True, capture_output=True)
        for directory in (*initializer.DIRECTORIES, "cache"):
            folder = self.project / directory
            folder.mkdir(exist_ok=True)
            (folder / "fixture.txt").write_bytes(b"fixture")
            result = subprocess.run(
                ["git", "-c", f"core.excludesFile={os.devnull}", "check-ignore", "--no-index", "--quiet", "--", f"{directory}/fixture.txt"],
                cwd=self.project, env=env, capture_output=True,
            )
            expected = 0 if directory in ("_deprecated", "_tmp", "cache") else 1
            self.assertEqual(result.returncode, expected, directory)

    def test_skill_metadata_and_resource_references(self):
        text = (SKILL / "SKILL.md").read_text()
        self.assertTrue(text.startswith("---\n"))
        frontmatter = text.split("---\n", 2)[1]
        self.assertRegex(frontmatter, r"(?m)^name: init-project$")
        description = re.search(r"(?m)^description: (.+)$", frontmatter).group(1)
        self.assertLessEqual(len(description), 1024)
        self.assertIn("帮我在当前文件夹初始化一个工程", description)
        self.assertIn("initialize a project folder", description)
        for reference in re.findall(r"(?:scripts|templates)/[A-Za-z_.]+", text):
            self.assertTrue((SKILL / reference).is_file(), reference)


if __name__ == "__main__":
    unittest.main()
