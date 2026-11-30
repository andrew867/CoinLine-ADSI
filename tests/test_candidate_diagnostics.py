import contextlib
import io
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from candidate_diagnostics import collect


class CandidateDiagnosticTests(unittest.TestCase):
    def test_categorical_only(self):
        state = json.dumps({"Status": "running", "ExitCode": 0, "OOMKilled": False,
                            "Health": {"Status": "unhealthy", "Log": [{"Output": "secret marker"}]}})
        def run(command, **kwargs):
            if "inspect" in command:
                result = state
            elif "ps" in command:
                result = "synthetic-id"
            elif "logs" in command:
                result = "ARI unavailable (TimeoutError) phase=connect\nignored credential secret marker\nApplication startup failed"
            elif "ari show apps" in command:
                result = "Application Name\ncoinline\n"
            elif "core show channels count" in command:
                result = "0 active channels\n"
            else:
                result = json.dumps({"database_ready": True, "ari_applications": 200})
            return SimpleNamespace(stdout=result)

        with patch("candidate_diagnostics.subprocess.run", side_effect=run), patch("candidate_diagnostics.httpx.Client") as client, contextlib.redirect_stdout(io.StringIO()) as output:
            client.return_value.__enter__.return_value.get.side_effect = [SimpleNamespace(status_code=200), SimpleNamespace(status_code=503)]
            report = collect(["docker", "compose", "-p", "synthetic"], {}, "8080")
        self.assertEqual(report["http"], {"/live": 200, "/health": 503})
        self.assertEqual(report["app_log_categories"]["ari_unavailable"], [["TimeoutError", "connect"]])
        self.assertTrue(report["app_dependency_probe"]["database_ready"])
        self.assertTrue(report["gateway_cli"]["coinline_registered"])
        self.assertNotIn("secret marker", output.getvalue())
