# Multi-agent SDLC pipeline on Hugging Face models

    requirements -> design -> development -> testing -> [run tests] -> review -> deployment -> maintenance
                                  ^______________ fail ______|____________|

Each agent is the same small Python class plus its own `skills/<name>/SKILL.md`.
A fixed Python orchestrator (not an LLM) decides what runs next. Agents share information
only through files, and each can write only the paths listed in its skill.

## Run it
    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    export HF_TOKEN=hf_...      # PowerShell: $env:HF_TOKEN="hf_..."
    python main.py --check      # are the configured models available? (uses a little credit)
    python main.py --approve "A command-line todo app that saves tasks to a JSON file"

Create the token in Hugging Face settings with permission to call Inference Providers.
Output goes to `runs/<timestamp>/` (docs, src, tests, review.md, run_log.json).

Offline tests, no token needed:  `python -m unittest discover -s tests -t .`

## Named skills
Each agent has 5 skills in `skills/<agent>/abilities/`. The `when` setting decides whether a skill is sent:
`always`, `first` (not fixing a failure), `fix` (after failed tests or review), or `keywords`
(a listed word appears in your request). Chosen skills are printed and saved to `skills_used.txt`.

## Safety
**Generated code runs on your machine when it is tested.** HF_TOKEN is not passed in its
environment and there is a timeout, but this is NOT a sandbox: the code can still read your
files and use the network. Use a container or VM, especially for requests or text you do not trust.
`--approve` reviews requirements and design only, not code before it runs.

## Add or change an agent
- Change behaviour: edit its SKILL.md.
- Change model: edit `config.yaml`, or the skill's `model:` tier.
- New agent: add a skill folder, then add it to `PHASES` and call it in `orchestrator.py`.

## Limits
- Meant for small Python standard-library projects; each run starts from scratch.
- The maintenance agent writes a plan; it does not change an existing codebase.
- Deployment only writes files. Nothing is deployed and the Dockerfile is not built or verified.
- All matching files are sent in each prompt, so large projects will exceed context limits.
- Passing tests and an AI review do not prove the code is correct. Review it yourself.
