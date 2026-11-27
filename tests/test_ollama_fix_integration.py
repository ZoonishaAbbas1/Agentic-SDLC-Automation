
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

from sdlc.llm import LLM


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.yaml"


@unittest.skipUnless(
    os.environ.get("RUN_OLLAMA_TESTS") == "1",
    "Set RUN_OLLAMA_TESTS=1 to run real-model tests",
)
class OllamaFixIntegrationTests(unittest.TestCase):

    def test_model_fixes_broken_python_function(self):
        config = yaml.safe_load(
            CONFIG_PATH.read_text(encoding="utf-8")
        )

        if "coding" not in config["models"]:
            self.fail("config.yaml has no 'coding' model tier.")

        llm = LLM(config)

        broken_code = """
def calculate_total(price, quantity):
    # Bug: should multiply price by quantity
    return price + quantity
"""

        response = llm.chat(
            "coding",
            (
                "You are a senior Python developer. "
                "Fix the bug in the supplied Python code. "
                "Return only the complete corrected Python code. "
                "Do not include explanations."
            ),
            (
                "Fix this function. It must calculate price multiplied "
                "by quantity, including zero and negative values:\n\n"
                + broken_code
            ),
            retries=1,
        )

        match = re.search(
            r"```(?:python)?\s*(.*?)```",
            response,
            flags=re.DOTALL | re.IGNORECASE,
        )

        code = match.group(1).strip() if match else response.strip()

        with tempfile.TemporaryDirectory() as temp_dir:
            script = Path(temp_dir) / "fixed_test.py"

            test_code = """

assert calculate_total(10, 3) == 30
assert calculate_total(5, 0) == 0
assert calculate_total(7, -2) == -14
assert calculate_total(-4, 3) == -12

print("DEFECT_FIX_PASS")
"""

            script.write_text(
                code + test_code,
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, "-I", str(script)],
                cwd=temp_dir,
                capture_output=True,
                text=True,
                timeout=15,
            )

        self.assertEqual(
            result.returncode,
            0,
            msg=(
                f"Generated code failed.\n"
                f"STDOUT:\n{result.stdout}\n"
                f"STDERR:\n{result.stderr}\n"
                f"Generated code:\n{code}"
            ),
        )

        self.assertIn("DEFECT_FIX_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
