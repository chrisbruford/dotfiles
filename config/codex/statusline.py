"""Render a Claude Code-style footer from the active Codex thread's MCP snapshot."""

import json
from pathlib import Path
import subprocess
import sys
import time


URI = "ui://dotfiles-statusline/footer"
TOOL = {
    "name": "statusline",
    "title": "Claude Code-style status line",
    "description": "Display the active Codex thread's context, Git branch and usage limits.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {"openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}},
}


def colored(value, color):
    return {"type": "text", "props": {"color": color}, "children": [value]}


def line(children):
    return {"type": "text", "props": {"preserveWhitespace": True}, "children": children}


def filled_blocks(percent, width):
    return min(width, max(0, int(percent * width / 100)))


def context_bar(percent):
    filled = filled_blocks(percent, 20)
    return [
        colored("█" * min(filled, 9), "green"),
        colored("█" * min(max(filled - 9, 0), 4), "#FFA500"),
        colored("█" * max(filled - 13, 0), "red"),
        "░" * (20 - filled),
        f" {int(percent)}%",
    ]


def git_line(cwd):
    if not cwd:
        return None
    try:
        result = subprocess.run(
            ["git", "--no-optional-locks", "-C", cwd, "rev-parse", "--show-toplevel", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, errors="replace", timeout=1,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None

    # Git still prints the root for a newly initialized repository with no HEAD.
    root, _, branch = result.stdout.rstrip("\n").partition("\n")
    if not root:
        return None
    repo = Path(root).name
    if result.returncode != 0:
        return line([repo])
    return line([repo, ":🌿 ", colored(branch, "#00BFFF")])


def limit_bar(label, window):
    percent = window["used_percent"]
    filled = filled_blocks(percent, 15)
    color = "red" if percent >= 90 else "yellow" if percent >= 70 else "green"
    parts = [
        colored(label, "status-metadata"),
        " ",
        colored("█" * filled + "░" * (15 - filled), color),
        f" {int(percent)}%",
    ]
    if window.get("resets_at") is not None:
        seconds = window["resets_at"] - int(time.time())
        hours, minutes = divmod(max(0, seconds) // 60, 60)
        reset = "now"
        if seconds > 0:
            reset = f"{hours}h {minutes}m" if hours else f"{minutes}m"
        parts.append(colored(f" resets {reset}", "status-metadata"))
    return line(parts)


def plan_limits(snapshots):
    for snapshot in snapshots:
        if snapshot["limit_id"] != "codex":
            continue
        windows = {
            window["window_minutes"]: window
            for window in (snapshot.get("primary_limit"), snapshot.get("secondary_limit"))
            if window
        }
        return [
            limit_bar(label, windows[minutes])
            for minutes, label in ((300, "5h"), (10080, "7d"))
            if minutes in windows
        ]
    return []


def render(state):
    thread = state.get("thread", {})
    model = thread.get("model", {}).get("display_name") or "Codex"
    usage = thread.get("usage", {})
    percent = usage.get("context", {}).get("used_percentage")
    cost = usage.get("cost") or {}
    summary = [colored(model, "cyan")]
    if percent is not None:
        summary.extend([" ", *context_bar(percent)])
    if cost.get("total_cost_usd") is not None:
        summary.extend([" | 💰", colored(f'${cost["total_cost_usd"]:.2f}', "yellow")])
    elif cost.get("total_credits") is not None:
        summary.extend([" | ", colored(f'{cost["total_credits"]:g} credits', "yellow")])

    lines = [line(summary)]
    git = git_line(thread.get("workspace", {}).get("cwd"))
    if git:
        lines.append(git)
    limits = plan_limits(state.get("account", {}).get("rate_limits", []))
    if limits:
        lines.append({"type": "row", "props": {"gap": 2, "rowGap": 0, "wrap": "wrap"}, "children": limits})
    return {"type": "col", "props": {"gap": 0}, "children": lines}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "dotfiles-statusline", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        return {"content": [{"type": "text", "text": f"Status line resource: {URI}"}]}
    if method == "resources/list":
        return {"resources": [{"name": "footer", "uri": URI, "mimeType": "application/json"}]}
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read" and params.get("uri") == URI:
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [{"uri": URI, "mimeType": "application/json", "text": json.dumps(render(state))}],
        }
    raise ValueError(f"Unsupported request: {method}")


def main():
    for message in sys.stdin.buffer:
        try:
            request = json.loads(message)
        except json.JSONDecodeError:
            print(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}), flush=True)
            continue

        if "id" not in request:
            continue
        response = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            response["result"] = respond(request["method"], request.get("params", {}))
        except (KeyError, TypeError, ValueError):
            response["error"] = {"code": -32602, "message": "Unsupported request or parameters"}
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
