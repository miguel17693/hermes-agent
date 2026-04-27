"""Tests for hermes_cli/markdown_commands.py."""

from pathlib import Path

import pytest

from hermes_cli.markdown_commands import (
    MarkdownCommand,
    discover_markdown_commands,
    expand_markdown_command,
)


@pytest.fixture
def hermes_home(tmp_path, monkeypatch):
    """Isolated HERMES_HOME with a commands/ dir."""
    home = tmp_path / ".hermes"
    home.mkdir()
    (home / "commands").mkdir()
    monkeypatch.setenv("HERMES_HOME", str(home))
    return home


def test_discover_no_dirs_returns_empty(tmp_path, monkeypatch):
    monkeypatch.setenv("HERMES_HOME", str(tmp_path / "nope"))
    cmds = discover_markdown_commands(cwd=tmp_path)
    assert cmds == {}


def test_discover_global_command(hermes_home, tmp_path):
    (hermes_home / "commands" / "review.md").write_text(
        "Please review $ARGUMENTS for bugs.\n", encoding="utf-8"
    )
    cmds = discover_markdown_commands(cwd=tmp_path)
    assert "review" in cmds
    assert isinstance(cmds["review"], MarkdownCommand)
    assert cmds["review"].template.strip() == "Please review $ARGUMENTS for bugs."


def test_frontmatter_description(hermes_home, tmp_path):
    (hermes_home / "commands" / "summary.md").write_text(
        "---\ndescription: Summarize the diff\n---\nSummarize: $ARGUMENTS\n",
        encoding="utf-8",
    )
    cmds = discover_markdown_commands(cwd=tmp_path)
    assert cmds["summary"].description == "Summarize the diff"
    assert cmds["summary"].template.startswith("Summarize:")


def test_project_overrides_global(hermes_home, tmp_path):
    (hermes_home / "commands" / "review.md").write_text(
        "GLOBAL $ARGUMENTS", encoding="utf-8"
    )
    cwd = tmp_path / "proj"
    (cwd / ".hermes" / "commands").mkdir(parents=True)
    (cwd / ".hermes" / "commands" / "review.md").write_text(
        "PROJECT $ARGUMENTS", encoding="utf-8"
    )
    cmds = discover_markdown_commands(cwd=cwd)
    assert "PROJECT" in cmds["review"].template


def test_expand_substitutes_arguments(hermes_home, tmp_path):
    (hermes_home / "commands" / "echo.md").write_text(
        "You said: $ARGUMENTS!", encoding="utf-8"
    )
    cmds = discover_markdown_commands(cwd=tmp_path)
    assert expand_markdown_command("echo", "hello world", cmds) == "You said: hello world!"


def test_expand_empty_args(hermes_home, tmp_path):
    (hermes_home / "commands" / "go.md").write_text("Run: $ARGUMENTS", encoding="utf-8")
    cmds = discover_markdown_commands(cwd=tmp_path)
    assert expand_markdown_command("go", "", cmds) == "Run: "


def test_expand_unknown_returns_none(hermes_home, tmp_path):
    cmds = discover_markdown_commands(cwd=tmp_path)
    assert expand_markdown_command("nope", "x", cmds) is None
