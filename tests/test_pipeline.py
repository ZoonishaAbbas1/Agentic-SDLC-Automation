"""Offline tests with a scripted fake model. No token or credits needed."""
import json
import tempfile
import unittest
from pathlib import Path

import yaml

from sdlc.agent import Agent, load_skill
from sdlc.orchestrator import PHASES, Orchestrator
from sdlc.workspace import Workspace

ROOT = Path(__file__).resolve().parents[1]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text())


def block(path, content):
    return f"=== FILE: {path} ===\n{content}\n=== END FILE ===\n"


PLAN = block("docs/planning.md", "plan")
REQ = block("docs/requirements.md", "FR-1 add")
DESIGN = block("docs/design.md", "calc.add(a, b)")
BAD = block("src/calc.py", "def add(a, b):\n    return a - b")
GOOD = block("src/calc.py", "def add(a, b):\n    return a + b")
TEST = block("tests/test_calc.py",
             "import unittest, calc\nclass T(unittest.TestCase):\n"
             "    def test_add(self):\n        self.assertEqual(calc.add(2, 3), 5)")
DEPLOY = block("Dockerfile", "FROM python:3.12-slim")
MAINT = block("docs/maintenance.md", "notes")


class FakeLLM:
    def __init__(self, replies):
        self.replies, self.prompts = list(replies), []

    def chat(self, tier, system, user):
        self.prompts.append(user)
        return self.replies.pop(0)


class PipelineTests(unittest.TestCase):
    def run_pipeline(self, replies, **limits):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        config = {**CONFIG, "limits": {**CONFIG["limits"], **limits}}
        llm = FakeLLM(replies)
        orchestrator = Orchestrator(llm, config, ROOT / "skills", folder.name)
        return orchestrator.run("calculator"), llm, Path(folder.name)

    def test_failing_tests_are_fixed(self):
        ok, llm, out = self.run_pipeline(
            [PLAN, REQ, DESIGN, BAD, TEST, GOOD, DEPLOY, MAINT])
        self.assertTrue(ok)
        self.assertEqual(llm.replies, [])
        self.assertIn("Tests failed", llm.prompts[5])
        self.assertTrue((out / "Dockerfile").exists())

    def test_developer_can_dispute_a_test(self):
        wrong = TEST.replace("), 5)", "), 6)")
        ok, llm, _ = self.run_pipeline(
            [PLAN, REQ, DESIGN, GOOD, wrong, "TEST_BUG: 2+3 is 5", TEST, DEPLOY, MAINT])
        self.assertTrue(ok)

    def test_badly_formatted_document_is_still_saved(self):
        ok, llm, out = self.run_pipeline(
            [PLAN, REQ, BAD, GOOD, TEST, DEPLOY, "plain notes"])
        self.assertTrue(ok)
        self.assertEqual(llm.replies, [])
        self.assertIn("return a - b", (out / "docs/design.md").read_text())
        self.assertFalse((out / "src/calc.py").read_text().count("a - b"))

    def test_single_file_agent_recovers_fenced_plain_reply(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            skill = load_skill(ROOT / "skills" / "maintenance" / "SKILL.md")
            class Reply:
                def chat(self, *args):
                    return "```markdown\n# Project\n\nSetup\n```"
            _, written = Agent(skill, Reply(), workspace).run("write README.md")
            self.assertIn("README.md", written)
            self.assertIn("# Project", (Path(folder) / "README.md").read_text())

    def test_readme_is_only_allowed_to_maintenance(self):
        for phase in PHASES:
            skill = load_skill(ROOT / "skills" / phase / "SKILL.md")
            if phase == "maintenance":
                self.assertIn("README.md", skill.writes)
            else:
                self.assertNotIn("README.md", skill.writes)

    def test_file_blocks_parse_with_spacing_and_case(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            skill = load_skill(ROOT / "skills" / "planning" / "SKILL.md")
            class Reply:
                def chat(self, *args):
                    return "=== FILE: docs/planning.md ===\nPlan\n=== end file ==="
            _, written = Agent(skill, Reply(), workspace).run("plan")
            self.assertEqual(written, ["docs/planning.md"])

    def test_code_fences_are_removed_from_code_files(self):
        def fenced(path, code):
            return block(path, "```python\n" + code + "\n```")
        code = GOOD.split("\n", 1)[1].rsplit("\n=== END", 1)[0]
        test = TEST.split("\n", 1)[1].rsplit("\n=== END", 1)[0]
        ok, _, out = self.run_pipeline(
            [PLAN, REQ, DESIGN, fenced("src/calc.py", code), fenced("tests/test_calc.py", test), DEPLOY, MAINT])
        self.assertTrue(ok)
        self.assertNotIn("```", (out / "src/calc.py").read_text())

    def test_each_agent_has_five_named_skills(self):
        for phase in PHASES:
            skill = load_skill(ROOT / "skills" / phase / "SKILL.md")
            self.assertEqual(len(skill.abilities), 5, phase)

    def test_debugging_skills_load_only_when_fixing(self):
        for phase, name in [("implementation", "code-debugging"), ("testing", "test-debugging")]:
            skill = load_skill(ROOT / "skills" / phase / "SKILL.md")
            ability = next(a for a in skill.abilities if a.name == name)
            self.assertFalse(ability.applies("calculator", fixing=False))
            self.assertTrue(ability.applies("calculator", fixing=True))

    def test_keyword_skills_match_whole_words(self):
        skill = load_skill(ROOT / "skills" / "testing" / "SKILL.md")
        ability = next(a for a in skill.abilities if a.name == "exception-testing")
        self.assertTrue(ability.applies("divide must raise ValueError", False))
        self.assertFalse(ability.applies("praise the user", False))

    def test_follows_the_seven_sdlc_phases(self):
        self.assertEqual(PHASES, ["planning", "requirements", "design", "implementation",
                                  "testing", "deployment", "maintenance"])
        ok, _, out = self.run_pipeline(
            [PLAN, REQ, DESIGN, GOOD, TEST, DEPLOY, MAINT])
        self.assertTrue(ok)
        log = [entry["phase"] for entry in json.loads((out / "run_log.json").read_text())]
        self.assertEqual(log, ["planning", "requirements", "design", "implementation", "testing",
                               "test-run", "deployment", "maintenance", "pipeline"])

    def test_no_deployment_if_gates_fail(self):
        ok, _, out = self.run_pipeline([PLAN, REQ, DESIGN, BAD, TEST], max_fix_rounds=0)
        self.assertFalse(ok)
        self.assertFalse((out / "Dockerfile").exists())

    def test_unsafe_and_unpermitted_writes_are_blocked(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            for path in ["../x.py", "/tmp/x.py", "src/../../x.py", "tests/test_x.py"]:
                self.assertFalse(workspace.write(path, "x", ["src/*"]), path)

    def test_symlink_escape_is_blocked(self):
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as outside:
            link = Path(folder) / "src"
            try:
                link.symlink_to(outside, target_is_directory=True)
            except OSError as error:
                self.skipTest(f"Windows symlink privilege unavailable: {error}")
            self.assertFalse(Workspace(folder).write("src/escape.py", "x", ["src/*"]))
            self.assertFalse((Path(outside) / "escape.py").exists())

    def test_hanging_tests_time_out(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = Workspace(folder)
            workspace.write("tests/test_hang.py", "import time\ntime.sleep(30)", ["tests/*"])
            passed, output = workspace.run_tests(1)
            self.assertFalse(passed)
            self.assertIn("timed out", output)

    def test_zero_tests_is_not_a_pass(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "tests").mkdir()
            self.assertFalse(Workspace(folder).run_tests(10)[0])


if __name__ == "__main__":
    unittest.main()
