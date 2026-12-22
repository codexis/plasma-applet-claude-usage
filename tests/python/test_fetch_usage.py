import contextlib
import io
import json
import os
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'package', 'contents', 'code')))
import fetch_usage
from fetch_usage import UsageError

RATE_LIMITS = {
    "limits": [
        {"kind": "weekly_all", "percent": 67, "resets_at": "2026-12-24T22:00:00+00:00"},
        {"kind": "session", "percent": 38, "resets_at": "2026-12-22T13:20:00+00:00"},
    ],
    "extra_usage": None,
}
RESULT = {"type": "result", "subtype": "success", "is_error": False}


def assistant(**fields):
    return {"type": "assistant", "message": {"content": []}, **fields}


def stream(*events):
    return "\n".join(json.dumps(e) for e in events) + "\n"


GOOD_STREAM = stream(
    {"type": "system", "subtype": "init"},
    assistant(usage_report={"session": {}, "rate_limits": RATE_LIMITS}),
    RESULT,
)


class TestParseStream(unittest.TestCase):
    def assertCode(self, code, text):
        with self.assertRaises(UsageError) as ctx:
            fetch_usage.parse_stream(text)
        self.assertEqual(str(ctx.exception), code)

    def test_returns_rate_limits_unchanged(self):
        self.assertEqual(fetch_usage.parse_stream(GOOD_STREAM), RATE_LIMITS)

    def test_damaged_line_is_skipped(self):
        self.assertEqual(fetch_usage.parse_stream('{"type": "assis\n[]\n' + GOOD_STREAM), RATE_LIMITS)

    def test_damaged_report_line(self):
        self.assertCode("no_report", '{"type": "assistant", "usage_rep\n' + stream(RESULT))

    def test_empty_limits_are_a_valid_report(self):
        text = stream(assistant(usage_report={"rate_limits": {"limits": []}}), RESULT)
        self.assertEqual(fetch_usage.parse_stream(text), {"limits": []})

    def test_no_report_field_when_logged_out(self):
        self.assertCode("no_report", stream(assistant(), RESULT))

    def test_null_rate_limits_or_limits(self):
        for report in (None, {"rate_limits": None}, {"rate_limits": {"limits": None, "extra_usage": {}}}):
            with self.subTest(report=report):
                self.assertCode("unavailable", stream(assistant(usage_report=report), RESULT))

    def test_failed_or_missing_result(self):
        report = assistant(usage_report={"rate_limits": RATE_LIMITS})
        self.assertCode("cli_error", stream(report))
        self.assertCode("cli_error", stream(report, {**RESULT, "is_error": True}))
        self.assertCode("cli_error", stream(report, {**RESULT, "subtype": "error_during_execution"}))
        self.assertCode("cli_error", "")


class TestFindCli(unittest.TestCase):
    @patch('shutil.which', return_value="/usr/bin/claude")
    def test_path_first(self, _):
        self.assertEqual(fetch_usage.find_cli(), "/usr/bin/claude")

    @patch('shutil.which', return_value=None)
    def test_fallback_when_not_on_path(self, _):
        with patch('fetch_usage.CLI_FALLBACKS', [Path("/nonexistent/claude"), Path(sys.executable)]):
            self.assertEqual(fetch_usage.find_cli(), sys.executable)
        with patch('fetch_usage.CLI_FALLBACKS', [Path("/nonexistent/claude")]):
            self.assertIsNone(fetch_usage.find_cli())


class TestRunCli(unittest.TestCase):
    """Runs a stand-in for claude as a real process."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def fake_cli(self, body):
        cli = self.dir / "claude"
        cli.write_text("#!/bin/sh\n" + body)
        cli.chmod(0o755)
        return str(cli)

    def test_arguments(self):
        out = fetch_usage.run_cli(self.fake_cli('printf "%s\\n" "$@"\n'))
        self.assertEqual(out.splitlines(), fetch_usage.CLI_ARGS)
        self.assertEqual(out.splitlines()[:2], ["-p", "/usage"])
        self.assertIn("--setting-sources=", out.splitlines())

    def test_api_keys_do_not_reach_claude(self):
        env = {"ANTHROPIC_API_KEY": "k", "ANTHROPIC_AUTH_TOKEN": "t", "KEPT": "yes"}
        with patch.dict(os.environ, env):
            out = fetch_usage.run_cli(
                self.fake_cli('echo "${ANTHROPIC_API_KEY-unset} ${ANTHROPIC_AUTH_TOKEN-unset} $KEPT"\n'))
            self.assertEqual(os.environ["ANTHROPIC_API_KEY"], "k")
        self.assertEqual(out.strip(), "unset unset yes")

    def test_nonzero_exit(self):
        with self.assertRaises(UsageError) as ctx:
            fetch_usage.run_cli(self.fake_cli("echo secret >&2\nexit 1\n"))
        self.assertEqual(str(ctx.exception), "cli_error")

    def test_missing_binary(self):
        with self.assertRaises(UsageError) as ctx:
            fetch_usage.run_cli(str(self.dir / "absent"))
        self.assertEqual(str(ctx.exception), "no_cli")

    def test_timeout_kills_the_whole_group(self):
        pid_file = self.dir / "child.pid"
        cli = self.fake_cli(f"sleep 30 &\necho $! > '{pid_file}'\nwait\n")
        started = time.monotonic()
        with patch('fetch_usage.CLI_TIMEOUT', 1), self.assertRaises(UsageError) as ctx:
            fetch_usage.run_cli(cli)
        self.assertEqual(str(ctx.exception), "timeout")
        self.assertLess(time.monotonic() - started, 10)
        self.assertTrue(self.is_gone(int(pid_file.read_text())))

    @staticmethod
    def is_gone(pid):
        for _ in range(50):
            try:
                # A killed orphan may stay a zombie until init reaps it.
                if Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] == "Z":
                    return True
            except (FileNotFoundError, ProcessLookupError):
                return True
            time.sleep(0.05)
        os.kill(pid, signal.SIGKILL)
        return False


@patch('fetch_usage.MOCK_RESPONSE', None)
class TestMain(unittest.TestCase):
    @patch('fetch_usage.find_cli', return_value="claude")
    @patch('fetch_usage.run_cli', return_value=GOOD_STREAM)
    @patch('builtins.print')
    def test_main_success(self, mock_print, mock_run, _):
        fetch_usage.main()
        mock_run.assert_called_once_with("claude")
        mock_print.assert_called_once_with(json.dumps(RATE_LIMITS))

    @patch('fetch_usage.find_cli', return_value=None)
    @patch('builtins.print')
    def test_main_no_cli(self, mock_print, _):
        fetch_usage.main()
        mock_print.assert_called_once_with(json.dumps({"error": "no_cli"}))

    @patch('fetch_usage.find_cli', return_value="claude")
    @patch('fetch_usage.run_cli')
    @patch('builtins.print')
    def test_main_error_codes(self, mock_print, mock_run, _):
        for code in ("timeout", "cli_error"):
            with self.subTest(code=code):
                mock_print.reset_mock()
                mock_run.side_effect = UsageError(code)
                fetch_usage.main()
                mock_print.assert_called_once_with(json.dumps({"error": code}))

    @patch('fetch_usage.fetch_usage', side_effect=ValueError("something went wrong"))
    def test_main_unexpected_error(self, _):
        # Not patching print here: logging the traceback calls it too.
        with contextlib.redirect_stdout(io.StringIO()) as out, self.assertLogs(level='ERROR'):
            fetch_usage.main()
        self.assertEqual(out.getvalue(), json.dumps({"error": "unexpected: ValueError"}) + "\n")


if __name__ == '__main__':
    unittest.main()
