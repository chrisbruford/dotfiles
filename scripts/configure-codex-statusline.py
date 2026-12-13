"""Set the status line using Codex's own TOML editor."""

import json
from pathlib import Path
import subprocess
import sys
from threading import Timer


def request(server, method, params, request_id=None):
    message = {"method": method, "params": params}
    if request_id is not None:
        message["id"] = request_id
    server.stdin.write(json.dumps(message) + "\n")
    server.stdin.flush()
    if request_id is None:
        return

    for line in server.stdout:
        response = json.loads(line)
        if response.get("id") == request_id:
            if "error" in response:
                raise RuntimeError(response["error"]["message"])
            return
    raise RuntimeError(f"Codex exited before responding to {method}")


def configure(provider_path):
    settings = {
        "features.tui_extensions_statusline": True,
        "mcp_servers.dotfiles_statusline": {"command": "python3", "args": [str(provider_path)]},
        "tui.status_line_provider": {"server": "dotfiles_statusline", "tool": "statusline"},
    }
    edits = [
        {"keyPath": key, "value": value, "mergeStrategy": "replace"}
        for key, value in settings.items()
    ]
    with subprocess.Popen(
        ["codex", "app-server", "--stdio"],
        cwd=provider_path.parent,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as server:
        timeout = Timer(15, server.kill)
        timeout.start()
        try:
            request(server, "initialize", {
                "clientInfo": {"name": "dotfiles", "version": "1"},
                "capabilities": None,
            }, 1)
            request(server, "initialized", {})
            request(server, "config/batchWrite", {"edits": edits}, 2)
            server.stdin.close()
            if server.wait() != 0:
                raise RuntimeError(f"Codex app-server exited with status {server.returncode}")
        finally:
            if server.poll() is None:
                server.kill()
            timeout.cancel()


if __name__ == "__main__":
    try:
        configure(Path(sys.argv[1]).resolve())
    except (OSError, RuntimeError, ValueError) as error:
        sys.exit(f"codex: could not configure status line: {error}")
