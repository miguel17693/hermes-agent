"""Custom slash commands defined by user-authored markdown files.

Discovers ``*.md`` files under:
  1. ``$CWD/.hermes/commands/``  (project-local — wins on conflict)
  2. ``~/.hermes/commands/``      (user-global)

Each markdown file becomes a slash command: ``review.md`` → ``/review``.
The body of the file is treated as a prompt template that is injected as a
**user message** into the next conversation turn (same pattern used by
``agent/skill_commands.py``) — this keeps the system prompt stable so prompt
caching is preserved.

Substitution: occurrences of ``$ARGUMENTS`` in the template are replaced
with the trailing args the user typed after the slash command.

Optional YAML frontmatter::

    ---
    description: Run a code review on the staged diff
    ---
    Please review $ARGUMENTS using the team's checklist...

The frontmatter is optional and only ``description:`` is currently honored
(used by ``/help`` listings).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from hermes_constants import get_hermes_home


@dataclass(frozen=True)
class MarkdownCommand:
    """A user-authored slash command loaded from a markdown file."""

    name: str           # canonical command name without leading slash (e.g. "review")
    description: str    # short help string
    template: str       # prompt template body (post-frontmatter)
    path: Path          # source markdown file


def _parse_frontmatter(text: str) -> tuple[Dict[str, str], str]:
    """Very small YAML-frontmatter parser. Supports only ``key: value`` pairs.

    Returns ``({}, text)`` when no frontmatter is present so callers always
    receive a usable body.
    """
    if not text.startswith("---"):
        return {}, text
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return {}, text
    meta: Dict[str, str] = {}
    for raw in lines[1:end]:
        if ":" not in raw:
            continue
        key, _, val = raw.partition(":")
        meta[key.strip()] = val.strip().strip('"').strip("'")
    body = "\n".join(lines[end + 1:]).lstrip("\n")
    return meta, body


def _scan_dir(directory: Path, out: Dict[str, MarkdownCommand]) -> None:
    if not directory.exists() or not directory.is_dir():
        return
    for md in sorted(directory.glob("*.md")):
        try:
            text = md.read_text(encoding="utf-8")
        except Exception:
            continue
        name = md.stem.strip()
        if not name:
            continue
        meta, body = _parse_frontmatter(text)
        description = meta.get("description") or f"Custom command from {md.name}"
        out[name] = MarkdownCommand(
            name=name,
            description=description,
            template=body,
            path=md,
        )


def discover_markdown_commands(cwd: Optional[Path] = None) -> Dict[str, MarkdownCommand]:
    """Scan global + project markdown command dirs and return name → command.

    Project-local commands (``<cwd>/.hermes/commands/``) take precedence over
    user-global commands (``~/.hermes/commands/``).
    """
    commands: Dict[str, MarkdownCommand] = {}
    # Global first so project-local overrides win.
    _scan_dir(get_hermes_home() / "commands", commands)
    cwd_path = cwd if cwd is not None else Path.cwd()
    _scan_dir(cwd_path / ".hermes" / "commands", commands)
    return commands


def expand_markdown_command(
    name: str,
    args: str,
    commands: Dict[str, MarkdownCommand],
) -> Optional[str]:
    """Return the expanded prompt for ``name`` or ``None`` if not found.

    ``$ARGUMENTS`` in the template is substituted with ``args`` (which may be
    an empty string if the user typed nothing after the command).
    """
    cmd = commands.get(name)
    if cmd is None:
        return None
    return cmd.template.replace("$ARGUMENTS", args or "")
