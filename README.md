# Agentic SDLC Automation

An AI-powered Multi-Agent Software Development Lifecycle (SDLC) automation system built with Python and Ollama.

The project uses seven specialized AI agents to automate different phases of software development, from planning and requirements analysis to code generation, testing, deployment preparation, and maintenance.

## Features

- Seven specialized SDLC agents.
- Local AI model integration through Ollama.
- Automated project planning and requirements generation.
- Software architecture and design generation.
- Python source-code generation.
- Automated test generation and execution.
- Bounded bug-fixing cycles.
- Deployment configuration generation.
- Maintenance documentation.
- Configurable execution limits and logging.

## Architecture

| Agent | Responsibility |
|---|---|
| Planning | Project planning and feasibility |
| Requirements | Functional and technical requirements |
| Design | Software architecture and design |
| Implementation | Source-code generation |
| Testing | Test generation and execution |
| Deployment | Deployment configuration |
| Maintenance | Maintenance documentation |

## Tech Stack

- Python
- Ollama
- Qwen
- Pytest
- PyYAML

## Project Structure

```text
Agentic-SDLC-Automation/
├── main.py
├── config.yaml
├── Modelfile
├── requirements.txt
├── sdlc/
│   ├── agent.py
│   ├── llm.py
│   ├── orchestrator.py
│   └── workspace.py
├── skills/
│   ├── planning/
│   ├── requirements/
│   ├── design/
│   ├── implementation/
│   ├── testing/
│   ├── deployment/
│   └── maintenance/
└── tests/
```

## Installation

**Prerequisites:** Python 3.10+, Git, and Ollama.

1. Clone the repository:

```bash
git clone https://github.com/ZoonishaAbbas1/Agentic-SDLC-Automation.git
cd Agentic-SDLC-Automation
```

2. Create and activate a virtual environment:

```powershell
python -m venv venv
venv\Scripts\activate
```

3. Install dependencies:

```powershell
pip install -r requirements.txt
```

4. Make sure Ollama is running and the configured Qwen model is available.

5. Start the system:

```powershell
python main.py
```

## Testing

Run the regression tests:

```powershell
python -m pytest tests/ -v
```

For Ollama integration tests:

```powershell
$env:RUN_OLLAMA_TESTS="1"
python -m pytest tests/ -v
```

## Project Status

This project is an actively developing prototype.

Currently implemented: seven-agent SDLC orchestration, local Ollama integration, code generation, automated testing, bounded bug fixing, and deployment preparation.

Future improvements include complete application generation, automatic application execution, runtime verification.

