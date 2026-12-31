"""What changes from one coding agent to another. The rest of the audit never asks which one it is.

`claude-code` counts on the hooks and the agents of our plugin. `any` counts only on an agent that
reads files and runs commands.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from veteran_audit import workspace

GUIDES = Path(__file__).resolve().parent.parent.parent / "adapters"


@dataclass(frozen=True)
class Adapter:
    # Hooks save the answers and refuse any reading outside the project.
    has_hooks: bool
    models: Mapping[str, str] = field(default_factory=dict)


ADAPTERS = {
    "claude-code": Adapter(
        has_hooks=True, models={"light": "haiku", "medium": "sonnet", "strong": "opus", "strongest": "fable"}
    ),
    "any": Adapter(has_hooks=False),
}


def detect(plugin: str) -> str:
    """The adapter to use, decided by evidence, because a model may only guess which agent it is.

    Claude Code replaces `${CLAUDE_PLUGIN_ROOT}` in our page with a real folder. For any other agent,
    the shell turns it into an empty text.
    """
    has_our_hooks = bool(plugin) and (Path(plugin) / "hooks" / "hooks.json").is_file()
    return "claude-code" if has_our_hooks else "any"


def in_use(run: Path) -> Adapter:
    return ADAPTERS[workspace.read_state(run)["adapter"]]


def guide(name: str) -> str:
    """How this agent asks, starts auditors and receives their answers."""
    return (GUIDES / f"{name}.md").read_text(encoding="utf-8")
