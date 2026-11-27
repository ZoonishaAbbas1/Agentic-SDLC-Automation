"""One generic agent. What makes each agent different is its SKILL.md."""
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

OUTPUT_FORMAT = """
Return each file you create in exactly this format, with the full file content:
=== FILE: relative/path ===
<content>
=== END FILE ===
You may only write paths matching: {writes}
"""

FILE_BLOCK = re.compile(
    r"^\s*===\s*FILE:\s*(.+?)\s*===[ \t]*\r?\n(.*?)"
    r"^\s*===\s*END FILE\s*===[ \t]*$", re.M | re.S | re.I)

# A Markdown code fence wrapped around a whole file
FENCED = re.compile(r"\A\s*```[\w.+-]*[ \t]*\n(.*?)\n?^```[ \t]*\s*\Z", re.M | re.S)


def strip_fence(path, content):
    """Remove a wrapping code fence. Markdown files are left as they are."""
    match = None if path.endswith(".md") else FENCED.match(content)
    return match.group(1) + "\n" if match else content


@dataclass
class Skill:
    name: str
    description: str
    model: str
    reads: list
    writes: list
    instructions: str
    abilities: list = field(default_factory=list)


@dataclass
class Ability:
    name: str
    when: str            # always | first | fix | keywords
    instructions: str
    keywords: list = field(default_factory=list)

    def applies(self, request, fixing):
        if self.when == "keywords":
            return any(re.search(rf"\b{re.escape(str(k))}\b", request, re.I)
                       for k in self.keywords)
        return {"always": True, "first": not fixing, "fix": fixing}[self.when]


def read_markdown(path):
    """Split a skill file into (settings, text). utf-8-sig copes with Notepad."""
    _, header, body = path.read_text(encoding="utf-8-sig").split("---", 2)
    return yaml.safe_load(header), body.strip()


def load_ability(path):
    settings, body = read_markdown(path)
    ability = Ability(instructions=body, **settings)
    if ability.when not in ("always", "first", "fix", "keywords"):
        raise ValueError(f"{path}: unknown 'when' value: {ability.when}")
    return ability


def load_skill(path):
    path = Path(path)
    settings, body = read_markdown(path)
    abilities = [load_ability(f) for f in sorted((path.parent / "abilities").glob("*.md"))]
    return Skill(instructions=body, abilities=abilities, **settings)


class Agent:
    def __init__(self, skill, llm, workspace):
        self.skill, self.llm, self.workspace = skill, llm, workspace

    def run(self, request, feedback=""):
        """Call the model, save permitted files. Returns (reply, written_paths)."""
        system = self.skill.instructions
        # Plain Python rules choose the skills; no extra model call is needed.
        fixing = "Tests failed:" in feedback or "Code review failed:" in feedback
        selected = [a for a in self.skill.abilities if a.applies(request, fixing)]
        if selected:
            names = ", ".join(a.name for a in selected)
            print(f"    {self.skill.name} skills: {names}")
            with open(self.workspace.root / "skills_used.txt", "a", encoding="utf-8") as log:
                log.write(f"{self.skill.name}: {names}\n")
            for ability in selected:
                system += f"\n\n## Skill: {ability.name}\n{ability.instructions}"
        if self.skill.writes:
            system += "\n" + OUTPUT_FORMAT.format(writes=", ".join(self.skill.writes))
        prompt = f"# User request\n{request}\n\n# Project files\n"
        prompt += self.workspace.context(self.skill.reads) or "(none yet)"
        if feedback:
            prompt += f"\n\n# Feedback to address\n{feedback}"

        reply = self.llm.chat(self.skill.model, system, prompt)
        written = []
        for path, content in FILE_BLOCK.findall(reply.replace("\r\n", "\n")):
            content = strip_fence(path.strip(), content)
            if self.workspace.write(path.strip(), content, self.skill.writes):
                written.append(path.strip())

        # Small models often ignore the file format. An agent that owns exactly one
        # document gets its whole reply saved as that document.
        literal_targets = [p for p in self.skill.writes if not any(c in p for c in "*?[")]
        mentioned = [p for p in literal_targets if p.lower() in request.lower()]
        default_doc = "docs/maintenance.md" if "docs/maintenance.md" in literal_targets else ""
        target = (self.skill.writes[0] if len(self.skill.writes) == 1 else
                  mentioned[0] if len(mentioned) == 1 else default_doc)
        recoverable = target.startswith("docs/") or target == "README.md"
        if not written and recoverable and not any(c in target for c in "*?[") and reply.strip():
            text = reply.strip()
            whole_fence = FENCED.match(text)
            if whole_fence:
                text = whole_fence.group(1)
            text = re.sub(r"^===\s*(?:FILE: .+?|END FILE)\s*===[ \t]*\n?", "", text, flags=re.M | re.I)
            if self.workspace.write(target, text.strip() + "\n", self.skill.writes):
                print(f"    ! format not followed; saved whole reply as {target}")
                written.append(target)
        return reply, written
