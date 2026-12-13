import json
from pathlib import Path
import subprocess
import sys
import unittest


PROVIDER = Path(__file__).resolve().parents[1] / "config" / "codex" / "statusline.py"
URI = "ui://dotfiles-statusline/footer"


def footer(state):
    commands = [
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
        {
            "jsonrpc": "2.0", "id": 2, "method": "resources/read",
            "params": {"uri": URI, "_meta": {"com.openai/codex-statusline-state": state}},
        },
    ]
    result = subprocess.run(
        [sys.executable, str(PROVIDER)],
        input="".join(json.dumps(command) + "\n" for command in commands),
        text=True, capture_output=True, check=True, timeout=5,
    )
    tools, resource = map(json.loads, result.stdout.splitlines())
    entrypoint, = tools["result"]["tools"][0]["_meta"]["openai/ui"]["entrypoints"]
    assert entrypoint == {"type": "statusline", "resourceUri": URI}
    return json.loads(resource["result"]["contents"][0]["text"])


def visible_text(node):
    if isinstance(node, str):
        return node
    return "".join(map(visible_text, node["children"]))


class CodexStatusLineTests(unittest.TestCase):
    def test_formats_context_and_labels_usage_windows_by_duration(self):
        tree = footer({
            "thread": {
                "model": {"display_name": "GPT Test"},
                "usage": {"context": {"used_percentage": 75.8}, "cost": {"total_cost_usd": 1.23}},
            },
            "account": {
                "rate_limits": [{
                    "limit_id": "codex",
                    "primary_limit": {"used_percent": 103, "window_minutes": 10080, "resets_at": 0},
                    "secondary_limit": {"used_percent": 0, "window_minutes": 300, "resets_at": None},
                }],
            },
        })
        summary, limits = tree["children"]
        self.assertEqual(visible_text(summary), "GPT Test " + "█" * 15 + "░" * 5 + " 75% | 💰$1.23")
        self.assertEqual(
            [visible_text(window) for window in limits["children"]],
            ["5h " + "░" * 15 + " 0%", "7d " + "█" * 15 + " 103% resets now"],
        )

    def test_startup_snapshot_can_omit_usage_and_git(self):
        tree = footer({})
        self.assertEqual(len(tree["children"]), 1)
        self.assertEqual(visible_text(tree), "Codex")
