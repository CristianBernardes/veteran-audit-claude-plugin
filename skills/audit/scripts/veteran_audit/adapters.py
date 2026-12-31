"""What changes from one coding agent to another. The rest of the audit never asks which one it is.

`claude-code` counts on the hooks and the agents of our plugin. `any` counts only on an agent that
reads files and runs commands.
"""

from pathlib import Path

GUIDES = Path(__file__).resolve().parent.parent.parent / "adapters"
ADAPTERS = {
    "claude-code": {
        "models": {"light": "haiku", "medium": "sonnet", "strong": "opus", "strongest": "fable"},
        # Hooks save the answers and refuse any reading outside the project.
        "has_hooks": True,
    },
    "any": {"models": {}, "has_hooks": False},
}


def detect(plugin):
    """The adapter to use, decided by evidence, because a model may only guess which agent it is.

    Claude Code replaces `${CLAUDE_PLUGIN_ROOT}` in our page with a real folder. For any other agent,
    the shell turns it into an empty text.
    """
    has_our_hooks = bool(plugin) and (Path(plugin) / "hooks" / "hooks.json").is_file()
    return "claude-code" if has_our_hooks else "any"


def guide(adapter):
    """How this agent asks, starts auditors and receives their answers."""
    return (GUIDES / f"{adapter}.md").read_text(encoding="utf-8")
