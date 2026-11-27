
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
class OllamaIntegrationTests(unittest.TestCase):

    def test_model_generates_working_python_code(self):
        config = yaml.safe_load(
            CONFIG_PATH.read_text(encoding="utf-8")
        )

        if "coding" not in config["models"]:
            self.fail(
                "The config.yaml models section has no 'coding' tier."
            )

        llm = LLM(config)

        response = llm.chat(
            "coding",
            "You are a Python developer. Return only valid Python code.",
            (
                "Write a Python function named add(a, b) that returns "
                "the sum of its two arguments. Return only the function "
                "definition. Do not include explanations."
            ),
            retries=1,
        )

        # Remove Markdown code fences if the model includes them.
        match = re.search(
            r"```(?:python)?\s*(.*?)```",
            response,
            flags=re.DOTALL | re.IGNORECASE,
        )
        code = match.group(1).strip() if match else response.strip()

        with tempfile.TemporaryDirectory() as temp_dir:
            script = Path(temp_dir) / "generated_test.py"
            script.write_text(
                code
                + "\n\nassert callable(add)\n"
                + "assert add(2, 3) == 5\n"
                + "assert add(-1, 1) == 0\n"
                + 'print("GENERATED_CODE_PASS")\n',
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
        self.assertIn("GENERATED_CODE_PASS", result.stdout)


if __name__ == "__main__":
    unittest.main()
