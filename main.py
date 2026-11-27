import argparse
import sys
from datetime import datetime
from pathlib import Path

import yaml

from sdlc.llm import LLM
from sdlc.orchestrator import Orchestrator

HERE = Path(__file__).resolve().parent


def ask_human(phase):
    print(f"\nReview docs/{phase}.md in the run folder.")
    return input("Press Enter to approve, or type the changes you want: ").strip()


def main():
    parser = argparse.ArgumentParser(description="Multi-agent SDLC pipeline")
    parser.add_argument("request", nargs="?", help="what to build")
    parser.add_argument("--check", action="store_true", help="test that each model responds")
    parser.add_argument("--approve", action="store_true",
                        help="pause for your approval after planning, requirements and design")
    parser.add_argument("--config", default=HERE / "config.yaml")
    args = parser.parse_args()
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    if not args.check and not args.request:
        parser.error("give a request, or use --check")
    llm = LLM(config)

    if args.check:
        ok = True
        for tier, model in config["models"].items():
            try:
                llm.chat(tier, "Be brief.", "Reply with the word OK.", retries=1)
                print(f"OK    {tier}: {model}")
            except Exception as error:
                ok = False
                print(f"FAIL  {tier}: {model}\n      {error}")
        return 0 if ok else 1

    run_dir = HERE / "runs" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    orchestrator = Orchestrator(llm, config, HERE / "skills", run_dir,
                                ask_human if args.approve else None)
    ok = orchestrator.run(args.request)
    print(f"\nLLM calls used: {llm.calls}\nOutput: {run_dir}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())