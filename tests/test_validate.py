import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from validate import validate  # noqa: E402

PLUGIN = "plugins/conventional-commit"


class ValidateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in (".claude-plugin", ".agents", "plugins"):
            shutil.copytree(ROOT / folder, self.root / folder)

    def edit(self, path, old, new):
        file = self.root / path
        text = file.read_text(encoding="utf-8")
        self.assertIn(old, text)
        file.write_text(text.replace(old, new), encoding="utf-8")

    def assert_problem(self, expected):
        problems = validate(self.root)
        self.assertTrue(any(expected in p for p in problems), problems)

    def test_repository_is_valid(self):
        self.assertEqual(validate(ROOT), [])

    def test_version_mismatch(self):
        self.edit(PLUGIN + "/plugin.json", "0.1.0", "0.2.0")
        self.assert_problem("disagree on version")

    def test_non_standard_frontmatter(self):
        self.edit(PLUGIN + "/skills/conventional-commit/SKILL.md", "license: MIT", "model: opus")
        self.assert_problem("non-standard frontmatter keys: model")

    def test_unquoted_colon_is_invalid_yaml(self):
        self.edit(PLUGIN + "/skills/conventional-commit/SKILL.md", "Use when the user", "Use when: the user")
        self.assert_problem("wrap the value in quotes")

    def test_unlisted_plugin(self):
        path = self.root / ".agents/plugins/marketplace.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["plugins"] = []
        path.write_text(json.dumps(data), encoding="utf-8")
        self.assert_problem("but plugins/ holds")

    def test_broken_json_is_reported(self):
        (self.root / PLUGIN / "plugin.json").write_text("{", encoding="utf-8")
        self.assert_problem("cannot read")


if __name__ == "__main__":
    unittest.main()
