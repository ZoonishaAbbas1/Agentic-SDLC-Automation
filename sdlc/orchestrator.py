
"""Runs the SDLC pipeline with a test gate and feedback loop."""
import json
from pathlib import Path

from .agent import Agent, load_skill
from .llm import BudgetExceeded
from .workspace import Workspace

PHASES = [
    "planning", "requirements", "design", "implementation",
    "testing", "deployment", "maintenance"
]

TITLES = {
    "planning": "Planning & Feasibility",
    "requirements": "Requirements Analysis",
    "design": "Design",
    "implementation": "Implementation (Coding)",
    "testing": "Testing",
    "deployment": "Deployment",
    "maintenance": "Maintenance"
}


class Orchestrator:
    def __init__(self, llm, config, skills_dir, run_dir, approve=None):
        self.workspace = Workspace(run_dir)
        self.limits = config["limits"]
        self.agents = {
            name: Agent(
                load_skill(Path(skills_dir) / name / "SKILL.md"),
                llm,
                self.workspace
            )
            for name in PHASES
        }
        self.approve = approve
        self.log = []

    def record(self, phase, result):
        self.log.append({"phase": phase, "result": result})
        print(f"[{phase}] {result}")
        (self.workspace.root / "run_log.json").write_text(
            json.dumps(self.log, indent=2)
        )

    def header(self, phase):
        print(
            f"\n=== Phase {PHASES.index(phase) + 1}/"
            f"{len(PHASES)}: {TITLES[phase]} ==="
        )

    def step(self, phase, request, feedback=""):
        """Run an agent; retry once if it produced no usable files."""
        agent = self.agents[phase]
        reply, written = agent.run(request, feedback)

        if not written and not (
            phase == "implementation" and self.test_bug(reply)
        ):
            reply, written = agent.run(
                request,
                feedback
                + "\nYour last reply had no valid file blocks. "
                  "Follow the file format exactly."
            )

            if not written and not (
                phase == "implementation" and self.test_bug(reply)
            ):
                raise RuntimeError(
                    f"{phase} agent produced no valid files"
                )

        self.record(
            phase,
            "wrote " + ", ".join(written)
            if written else "disputed a test"
        )
        return reply

    @staticmethod
    def test_bug(reply):
        return reply.strip().startswith("TEST_BUG:")

    def planning_step(self, phase, request):
        self.header(phase)
        feedback = ""
        max_approval_rounds = self.limits.get(
            "max_approval_rounds", 3
        )

        for attempt in range(max_approval_rounds + 1):
            self.step(phase, request, feedback)

            if not self.approve:
                return

            feedback = self.approve(phase)

            if not feedback:
                return

            if attempt == max_approval_rounds:
                raise RuntimeError(
                    f"{phase} exceeded "
                    f"{max_approval_rounds} approval rounds"
                )

    def build(self, request):
        self.header("implementation")
        self.step("implementation", request)

        self.header("testing")
        self.step("testing", request)

        rounds = self.limits["max_fix_rounds"]

        for attempt in range(rounds + 1):
            passed, output = self.workspace.run_tests(
                self.limits["test_timeout_sec"]
            )

            self.record(
                "test-run",
                f"Attempt {attempt + 1}/{rounds + 1}: "
                f"{'PASS' if passed else 'FAIL'}"
            )

            (self.workspace.root / "test_output.txt").write_text(
                f"Attempt {attempt + 1}\n\n{output}",
                encoding="utf-8"
            )

            if passed:
                return True

            if attempt == rounds:
                return False

            feedback = (
                f"Tests failed on attempt {attempt + 1}.\n"
                f"Fix the underlying implementation problem.\n\n"
                f"Test output:\n{output}"
            )

            reply = self.step("implementation", request, feedback)

            if self.test_bug(reply):
                self.step(
                    "testing",
                    request,
                    feedback
                    + "\nDeveloper's objection:\n"
                    + reply
                    + "\nRecheck the disputed test against the "
                      "requirements and design. Do not remove a valid test."
                )

        return False

    def run(self, request):
        (self.workspace.root / "request.txt").write_text(
            request, encoding="utf-8"
        )

        try:
            self.planning_step("planning", request)
            self.planning_step("requirements", request)
            self.planning_step("design", request)

            if not self.build(request):
                self.record(
                    "pipeline",
                    "STOPPED: tests not passed; not preparing deployment"
                )
                return False

            for phase in ("deployment", "maintenance"):
                self.header(phase)
                self.step(phase, request)

        except BudgetExceeded as error:
            self.record("pipeline", f"STOPPED: {error}")
            return False

        except Exception as error:
            self.record("pipeline", f"ERROR: {error}")
            return False

        self.record("pipeline", "SUCCESS")
        return True
