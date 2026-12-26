import unittest
import tempfile
from pathlib import Path
from reducetoken.agent_adapters import AgentAdapterManager, GlobalAdapterManager


class TestAgentAdapters(unittest.TestCase):
    def test_clean_mode_no_files(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            mgr = AgentAdapterManager(root)
            res = mgr.setup_by_agent("clean")
            self.assertEqual(len(res), 0)
            res = mgr.setup_by_agent("none")
            self.assertEqual(len(res), 0)

    def test_cursor_modern_encapsulation(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            mgr = AgentAdapterManager(root)
            # Modern hidden mode (.cursor/rules/)
            res = mgr.setup_by_agent("cursor", root_rules=False)
            self.assertEqual(len(res), 1)
            self.assertTrue((root / ".cursor" / "rules" / "token-saver.mdc").is_file())
            self.assertFalse((root / ".cursorrules").exists())

    def test_agents_standard_hidden_encapsulation(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            mgr = AgentAdapterManager(root)
            # Modern hidden mode (.agents/rules/)
            res = mgr.setup_by_agent("antigravity", root_rules=False)
            self.assertEqual(len(res), 1)
            self.assertTrue((root / ".agents" / "rules" / "token-saver.md").is_file())
            self.assertFalse((root / "AGENTS.md").exists())
            self.assertFalse((root / "GEMINI.md").exists())

    def test_legacy_root_rules(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            mgr = AgentAdapterManager(root)
            res = mgr.setup_by_agent("antigravity", root_rules=True)
            self.assertEqual(len(res), 2)
            self.assertTrue((root / "AGENTS.md").is_file())
            self.assertTrue((root / "GEMINI.md").is_file())

    def test_skill_files_synced_and_concise(self):
        repo_root = Path(__file__).resolve().parent.parent
        plugin_skill = repo_root / "plugins" / "reduce-token" / "skills" / "reduce-token" / "SKILL.md"
        s2 = plugin_skill.read_text(encoding="utf-8")
        agents_skill = repo_root / ".agents" / "skills" / "reduce-token" / "SKILL.md"
        if agents_skill.is_file():
            self.assertEqual(agents_skill.read_text(encoding="utf-8"), s2)
        self.assertLessEqual(len(s2.splitlines()), 55)
        self.assertIn("--format ai", s2)
        self.assertIn("rt web", s2)
        self.assertIn("Mermaid", s2)

    def test_global_install_no_folder_scatter_for_undetected_tools(self):
        with tempfile.TemporaryDirectory() as tmp_home:
            home = Path(tmp_home)
            # Only .gemini exists on this machine
            (home / ".gemini").mkdir()
            gm = GlobalAdapterManager(home_dir=home)
            res = gm.setup_all_global()

            self.assertTrue((home / ".reducetoken" / "skills" / "reduce-token" / "SKILL.md").is_file())
            self.assertTrue((home / ".reducetoken" / "rules" / "AGENTS.md").is_file())
            self.assertTrue((home / ".gemini" / "config" / "plugins" / "reduce-token" / "SKILL.md").is_file() or
                            (home / ".gemini" / "config" / "plugins" / "reduce-token" / "skills" / "reduce-token" / "SKILL.md").is_file())
            # Undetected tools must NOT have folders created in $HOME
            self.assertFalse((home / ".claude").exists())
            self.assertFalse((home / ".cursor").exists())
            self.assertFalse((home / ".config" / "opencode").exists())
            self.assertFalse((home / ".agents").exists())
            self.assertIn("not detected", res["Claude Code"])


if __name__ == "__main__":
    unittest.main()
