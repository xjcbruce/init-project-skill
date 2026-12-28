"""Installation tests using isolated temporary home directories."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = SKILL / "scripts"
sys.path.insert(0, str(SCRIPTS))
import install as installer  # noqa: E402
from init_project import ConflictError  # noqa: E402


class InstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="init-project-install-test-")
        self.addCleanup(temporary.cleanup)
        # The installer rejects symlinked path components such as /var on macOS.
        self.root = Path(temporary.name).resolve()
        self.home = self.root / "fake home 中文"
        self.source = self.root / "source skill"
        self.source.mkdir()
        (self.source / "SKILL.md").write_text("---\nname: init-project\ndescription: fixture\n---\n# Original\n")
        (self.source / "scripts").mkdir()
        (self.source / "scripts/tool.py").write_text("# fixture\n")
        self.env = dict(os.environ, HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        for key in ("DSH_HOME", "DSH_AGENTS_HOME"):
            self.env.pop(key, None)

    def cli(self, *args, extra_env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "install.py"), *map(str, args)],
            cwd=self.root,
            env=dict(self.env, **(extra_env or {})),
            capture_output=True,
            text=True,
            timeout=20,
        )

    def install_fixture(self, agents=installer.AGENTS, mode="symlink", **kwargs):
        actions = installer.plan_install(self.source, self.home, agents, mode, **kwargs)
        for action in actions:
            installer.apply_install(action, self.source)
        return actions

    def expected_paths(self, home=None):
        home = home or self.home
        return [home / directory / "skills/init-project" for directory in (".agents", ".codex", ".cursor", ".dsh")]

    def test_default_four_paths_point_directly_to_source(self):
        actions = self.install_fixture()
        self.assertEqual([action.destination for action in actions], self.expected_paths())
        for path in self.expected_paths():
            self.assertTrue(path.is_symlink())
            self.assertEqual(path.resolve(), self.source)
            self.assertEqual(Path(os.readlink(path)), self.source)

    def test_repeated_install_keeps_existing_links_unchanged(self):
        self.install_fixture()
        before = {path: (os.readlink(path), path.lstat().st_mtime_ns) for path in self.expected_paths()}
        actions = self.install_fixture()
        self.assertTrue(all(action.operation == "keep" for action in actions))
        for path, expected in before.items():
            self.assertEqual((os.readlink(path), path.lstat().st_mtime_ns), expected)

    def test_source_changes_are_visible_through_every_link(self):
        self.install_fixture()
        (self.source / "SKILL.md").write_text("updated source")
        for path in self.expected_paths():
            self.assertEqual((path / "SKILL.md").read_text(), "updated source")

    def test_existing_relative_same_source_link_is_preserved(self):
        destination = self.expected_paths()[0]
        destination.parent.mkdir(parents=True)
        destination.symlink_to(os.path.relpath(self.source, destination.parent), target_is_directory=True)
        actions = installer.plan_install(self.source, self.home, ("pi",))
        self.assertEqual([action.operation for action in actions], ["keep"])

    def test_file_directory_foreign_link_broken_link_and_loop_are_conflicts(self):
        for kind in ("file", "directory", "foreign-link", "broken-link", "loop"):
            with self.subTest(kind=kind):
                home = self.root / f"conflict-{kind}"
                target = home / ".dsh/skills/init-project"
                target.parent.mkdir(parents=True)
                if kind == "file":
                    target.write_bytes(b"untouched")
                elif kind == "directory":
                    target.mkdir()
                    (target / "sentinel").write_bytes(b"untouched")
                elif kind == "foreign-link":
                    target.symlink_to(self.root, target_is_directory=True)
                elif kind == "broken-link":
                    target.symlink_to(self.root / "absent", target_is_directory=True)
                else:
                    target.symlink_to(target)
                before = target.lstat()
                with self.assertRaises(ConflictError):
                    installer.plan_install(self.source, home, installer.AGENTS)
                self.assertEqual(target.lstat().st_mtime_ns, before.st_mtime_ns)
                self.assertFalse((home / ".agents").exists())
                self.assertFalse((home / ".cursor").exists())
                if kind == "file":
                    self.assertEqual(target.read_bytes(), b"untouched")
                elif kind == "directory":
                    self.assertEqual((target / "sentinel").read_bytes(), b"untouched")

    def test_parent_symlink_is_rejected_before_creating_other_roots(self):
        self.home.mkdir()
        external = self.root / "external"
        external.mkdir()
        (self.home / ".cursor").symlink_to(external, target_is_directory=True)
        with self.assertRaises(ConflictError):
            installer.plan_install(self.source, self.home, installer.AGENTS)
        self.assertEqual(list(external.iterdir()), [])
        self.assertFalse((self.home / ".agents").exists())

    def test_parent_file_is_rejected_without_creating_other_roots(self):
        self.home.mkdir()
        (self.home / ".cursor").write_bytes(b"untouched")
        with self.assertRaises((ConflictError, OSError)):
            installer.plan_install(self.source, self.home, installer.AGENTS)
        self.assertEqual((self.home / ".cursor").read_bytes(), b"untouched")
        self.assertFalse((self.home / ".agents").exists())

    def test_missing_or_incomplete_source_is_rejected(self):
        for source in (self.root / "missing", self.root):
            with self.subTest(source=source):
                with self.assertRaises((ConflictError, OSError)):
                    installer.plan_install(source, self.home, installer.AGENTS)
                self.assertFalse(self.home.exists())

    def test_nested_destinations_and_source_overlap_are_rejected(self):
        with self.assertRaises(ConflictError):
            installer.plan_install(self.source, self.home, installer.AGENTS, dsh_home=self.expected_paths()[0])
        with self.assertRaises(ConflictError):
            installer.plan_install(self.source, self.source, ("cursor",), "copy")
        self.assertFalse(self.home.exists())

    def test_single_agent_destinations(self):
        expected = {
            "pi": self.expected_paths()[:1],
            "codex": self.expected_paths()[:2],
            "cursor": [self.expected_paths()[2]],
            "deepseek": [self.expected_paths()[0], self.expected_paths()[3]],
        }
        for agent, paths in expected.items():
            with self.subTest(agent=agent):
                actions = installer.plan_install(self.source, self.home, (agent,))
                self.assertEqual([action.destination for action in actions], paths)
                self.assertFalse(self.home.exists())

    def test_copy_is_real_directory_and_does_not_auto_update(self):
        self.install_fixture(("cursor",), "copy")
        target = self.expected_paths()[2]
        self.assertTrue(target.is_dir())
        self.assertFalse(target.is_symlink())
        original = (target / "SKILL.md").read_bytes()
        (self.source / "SKILL.md").write_text("new version")
        self.assertEqual((target / "SKILL.md").read_bytes(), original)
        self.assertFalse((self.home / ".agents").exists())
        with self.assertRaises(ConflictError):
            installer.plan_install(self.source, self.home, ("cursor",), "copy")
        self.assertEqual((target / "SKILL.md").read_bytes(), original)

    def test_copy_excludes_caches_and_does_not_follow_resource_links(self):
        (self.source / "__pycache__").mkdir()
        (self.source / "__pycache__/fixture.pyc").write_bytes(b"cache")
        (self.source / "scripts/fixture.pyc").write_bytes(b"cache")
        external = self.root / "external.txt"
        external.write_bytes(b"external")
        (self.source / "resource-link").symlink_to(external)
        self.install_fixture(("cursor",), "copy")
        target = self.expected_paths()[2]
        self.assertFalse((target / "__pycache__").exists())
        self.assertFalse((target / "scripts/fixture.pyc").exists())
        self.assertTrue((target / "resource-link").is_symlink())
        self.assertEqual(external.read_bytes(), b"external")

    def test_install_dry_run_has_zero_writes(self):
        result = self.cli("--home", self.home, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("未写入", result.stdout)
        self.assertFalse(self.home.exists())

    def test_explicit_fake_home_ignores_inherited_dsh_home(self):
        external = self.root / "must-not-be-used"
        result = self.cli("--home", self.home, extra_env={"DSH_HOME": str(external)})
        self.assertEqual(result.returncode, 0, result.stderr)
        for path in self.expected_paths():
            self.assertEqual(path.resolve(), SKILL)
        self.assertFalse(external.exists())

    def test_dsh_home_environment_is_honored(self):
        custom = self.root / "custom Harness 中文"
        result = self.cli("--agent", "deepseek", extra_env={"DSH_HOME": str(custom)})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((custom / "skills/init-project").resolve(), SKILL)
        self.assertEqual(self.expected_paths()[0].resolve(), SKILL)
        self.assertFalse((self.home / ".dsh").exists())
        self.assertFalse((self.home / ".cursor").exists())

    def test_dsh_home_option_and_repeated_agent_selection(self):
        custom = self.root / "explicit dsh"
        result = self.cli("--home", self.home, "--dsh-home", custom, "--agent", "pi", "--agent", "deepseek")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((custom / "skills/init-project").is_symlink())
        self.assertTrue(self.expected_paths()[0].is_symlink())
        self.assertFalse((self.home / ".cursor").exists())
        self.assertFalse((self.home / ".codex").exists())

    def test_real_installer_repeat_and_cli_conflict_do_not_overwrite(self):
        result = self.cli("--home", self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        before = {path: path.lstat().st_mtime_ns for path in self.expected_paths()}
        result = self.cli("--home", self.home)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual({path: path.lstat().st_mtime_ns for path in self.expected_paths()}, before)
        result = self.cli("--home", self.home, "--agent", "cursor", "--mode", "copy")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("安装冲突", result.stderr)
        self.assertTrue(self.expected_paths()[2].is_symlink())

    def test_installed_link_and_copy_can_initialize_a_different_directory(self):
        for mode in ("symlink", "copy"):
            with self.subTest(mode=mode):
                home = self.root / f"consumer-{mode}"
                result = self.cli("--home", home, "--agent", "cursor", "--mode", mode)
                self.assertEqual(result.returncode, 0, result.stderr)
                project = self.root / f"工程 {mode}"
                project.mkdir()
                installed = home / ".cursor/skills/init-project"
                result = subprocess.run(
                    [sys.executable, str(installed / "scripts/init_project.py"), "--target", str(project)],
                    cwd=self.root, env=self.env, capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual((project / "AGENTS.md").read_bytes(), (SKILL / "templates/AGENTS.md").read_bytes())
                self.assertTrue((project / "apps").is_dir())
                self.assertFalse((project / ".git").exists())
                self.assertFalse((installed / "scripts/__pycache__").exists())


if __name__ == "__main__":
    unittest.main()
