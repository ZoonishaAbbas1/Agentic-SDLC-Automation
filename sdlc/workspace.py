
"""Shared project folder: agents communicate only through these files."""

import os
import signal
import subprocess
import sys
import json
import textwrap

from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath


class Workspace:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def write(self, path, content, allowed):
        parts = PurePosixPath(path).parts

        safe = (
            parts
            and not PurePosixPath(path).is_absolute()
            and ".." not in parts
            and "\\" not in path
            and path == "/".join(parts)
        )

        if not safe or not any(
            fnmatchcase(path, pattern) for pattern in allowed
        ):
            print(f"    ! blocked write: {path}")
            return False

        target = self.root.joinpath(*parts)
        if not target.resolve().is_relative_to(self.root):
            print(f"    ! blocked write: {path}")
            return False
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.resolve().is_relative_to(self.root):
            print(f"    ! blocked write: {path}")
            return False
        target.write_text(content, encoding="utf-8")

        return True

    def context(self, patterns):
        chunks = []

        for file in sorted(self.root.rglob("*")):
            name = file.relative_to(self.root).as_posix()

            if (
                file.is_file()
                and "__pycache__" not in name
                and any(fnmatchcase(name, p) for p in patterns)
            ):
                text = file.read_text(
                    encoding="utf-8",
                    errors="replace"
                )
                chunks.append(f"--- {name} ---\n{text}")

        return "\n".join(chunks)

    def run_tests(self, timeout):
        """Run unittest and check the actual test results."""

        runner_code = textwrap.dedent(r'''
            import json
            import unittest

            loader = unittest.TestLoader()
            suite = loader.discover("tests")

            runner = unittest.TextTestRunner(verbosity=2)
            result = runner.run(suite)

            summary = {
                "tests_run": result.testsRun,
                "failures": len(result.failures),
                "errors": len(result.errors),
                "skipped": len(result.skipped),
                "successful": result.wasSuccessful()
            }

            print("TEST_SUMMARY:" + json.dumps(summary))
        ''')

        env = {
            k: os.environ[k]
            for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP")
            if k in os.environ
        }

        env["PYTHONPATH"] = str(self.root / "src")
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        process = subprocess.Popen(
            [sys.executable, "-c", runner_code],
            cwd=self.root,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
            start_new_session=(os.name == "posix"),
            creationflags=(
                subprocess.CREATE_NEW_PROCESS_GROUP
                if os.name == "nt" else 0
            )
        )

        try:
            output, _ = process.communicate(timeout=timeout)

        except subprocess.TimeoutExpired:
            if os.name == "posix":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            else:
                killer = subprocess.run(
                    [
                        "taskkill",
                        "/PID",
                        str(process.pid),
                        "/T",
                        "/F"
                    ],
                    capture_output=True
                )

                # Some restricted Windows environments cannot terminate a
                # process tree. Always stop the direct test runner so
                # communicate() cannot wait for its remaining test code.
                if killer.returncode != 0 and process.poll() is None:
                    process.kill()

            process.communicate()

            return False, f"Tests timed out after {timeout}s"

        summary_line = next(
            (
                line for line in output.splitlines()
                if line.startswith("TEST_SUMMARY:")
            ),
            None
        )

        if not summary_line:
            return False, (
                "Test runner failed to produce a summary.\n"
                + output[-6000:]
            )

        try:
            summary = json.loads(
                summary_line[len("TEST_SUMMARY:"):]
            )

        except json.JSONDecodeError:
            return False, (
                "Invalid test summary.\n"
                + output[-6000:]
            )

        passed = (
            process.returncode == 0
            and summary["tests_run"] > 0
            and summary["failures"] == 0
            and summary["errors"] == 0
            and summary["skipped"] < summary["tests_run"]
            and summary["successful"]
        )

        return passed, output[-6000:]
