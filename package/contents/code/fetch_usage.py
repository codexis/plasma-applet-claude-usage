#!/usr/bin/env python3
"""
Runs Claude Code's built-in /usage command and prints the subscription limits
from its report as JSON to stdout. Called by the Plasma widget via DataSource.
Pass --debug to get verbose logging on stderr.

The widget itself never touches Claude credentials or the network: Claude Code
does the sign-in and the request. /usage does not call a model.
"""
import json
import logging
import os
import shutil
import signal
import subprocess
import sys
from pathlib import Path

logging.basicConfig(
    stream=sys.stderr,
    level=logging.DEBUG if "--debug" in sys.argv else logging.WARNING,
    format="%(levelname)s %(message)s",
)

# The prompt must be exactly "/usage": any other text would go to a model.
# --setting-sources=, --strict-mcp-config and --tools= keep the user's hooks,
# MCP servers and tools out of every poll. --bare would do that too, but it
# ignores the claude.ai login, so /usage would have no limits to report.
CLI_ARGS = [
    "-p", "/usage",
    "--output-format", "stream-json", "--verbose",
    "--no-session-persistence",
    "--strict-mcp-config", "--setting-sources=", "--tools=",
]
CLI_TIMEOUT = 30  # seconds; a normal run takes about one

# Tried when claude is not on PATH: a desktop session may lack ~/.local/bin.
CLI_FALLBACKS = [
    Path.home() / ".local" / "bin" / "claude",
    Path.home() / ".claude" / "local" / "claude",
]

# These take precedence over the subscription login, and an API-key session has
# no subscription limits. Dropped for the child process only.
API_KEY_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


class UsageError(Exception):
    """Carries an error code that main.qml turns into a message."""


def _find_project_root() -> Path | None:
    for parent in Path(__file__).resolve().parents:
        if (parent / ".git").exists():
            return parent
    return None


_root = _find_project_root()
MOCK_RESPONSE = (_root / "dev" / "mock" / "response.json") if _root else None


def find_cli():
    found = shutil.which("claude")
    if found:
        return found
    for path in CLI_FALLBACKS:
        if os.access(path, os.X_OK):
            return str(path)
    return None


def run_cli(cli):
    """Returns the stdout of `claude -p /usage`."""
    env = {k: v for k, v in os.environ.items() if k not in API_KEY_VARS}
    try:
        proc = subprocess.Popen(
            [cli, *CLI_ARGS],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=Path.home(),
            env=env,
            start_new_session=True,  # own process group, so a timeout kills children too
        )
    except FileNotFoundError:
        raise UsageError("no_cli") from None
    except OSError as e:
        logging.debug("Could not start claude: %s", type(e).__name__)
        raise UsageError("cli_error") from None

    try:
        out, _ = proc.communicate(timeout=CLI_TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        raise UsageError("timeout") from None

    if proc.returncode != 0:
        logging.debug("claude exited with code %s", proc.returncode)
        raise UsageError("cli_error")
    return out.decode("utf-8", errors="replace")


def parse_stream(text):
    """Returns usage_report.rate_limits from the stream-json output.

    Claude Code reports success even when it has no limits to show, so what is
    missing from the report is the only sign of what went wrong.
    """
    report = None
    has_report = False
    completed = False
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            logging.debug("Skipping a line that is not JSON")
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "assistant" and "usage_report" in event:
            report = event["usage_report"]
            has_report = True
        elif event.get("type") == "result":
            completed = event.get("subtype") == "success" and not event.get("is_error")

    if not completed:
        raise UsageError("cli_error")
    if not has_report:
        # Not logged in, an API-key session, or a Claude Code without usage_report.
        raise UsageError("no_report")
    rate_limits = report.get("rate_limits") if isinstance(report, dict) else None
    if not isinstance(rate_limits, dict) or not isinstance(rate_limits.get("limits"), list):
        # Claude Code could not get the limits: no network, rate limited, …
        raise UsageError("unavailable")
    return rate_limits


def fetch_usage():
    cli = find_cli()
    if not cli:
        raise UsageError("no_cli")
    return parse_stream(run_cli(cli))


def main():
    if MOCK_RESPONSE and MOCK_RESPONSE.exists():
        try:
            text = MOCK_RESPONSE.read_text()
            json.loads(text)  # validate
            logging.debug("Using mock response, skipping Claude Code")
            print(text)
            return
        except (json.JSONDecodeError, OSError) as e:
            logging.warning("Mock response invalid, falling back to Claude Code: %s", e)

    try:
        print(json.dumps(fetch_usage()))
    except UsageError as e:
        print(json.dumps({"error": str(e)}))
    except Exception as e:
        logging.exception("Unexpected error")
        print(json.dumps({"error": f"unexpected: {type(e).__name__}"}))


if __name__ == "__main__":
    main()
