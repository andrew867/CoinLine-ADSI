"""Alpha bootstrap and immutable manifest contract; no real release credentials."""

import copy
import contextlib
import io
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker

from deploy import bootstrap, alpha_manifest
from deploy.init_lab import initialize, settings


ROOT = Path(__file__).resolve().parents[1]


def fixture_manifest(root):
    """Structurally valid synthetic document, not a release or assertion of actual evidence."""
    digest = "a" * 64
    asset = {"name": "fixture.json", "sha256": digest}
    image = {"repository": "example.invalid/fixture", "digest": f"sha256:{digest}", "revision": "fixture",
             "platforms": [{"os": "linux", "architecture": "amd64", "digest": f"sha256:{digest}"}]}
    gateway = {**image, "module_inventory": asset}
    disabled = {"status": "disabled", "contract_version": "fixture", "evidence": [], "limitations": ["synthetic"]}
    return {
        "manifest_version": 1, "release_tag": "v0.0.0-alpha.1", "release_class": "standalone",
        "source_commit": "a" * 40, "created_utc": "2000-01-01T00:00:00Z",
        "components": {"app": image, "gateway": gateway, "terminal": image, "postgres": image},
        "compose": {"bundle": asset, "source_bundle": asset,
                    "files": {name: alpha_manifest.sha256(root / name) for name in ("compose.yaml", "deploy/postgres/00-roles.sh")},
                    "compose_minimum": "2.24.4", "python_minimum": "3.11", "schema_version": "fixture", "graph_version": 1},
        "verification": {"ci_run": "https://example.invalid/run", "report": asset, "required_gates_passed": True,
                         "cases": {f"AT{n:02}": "PASS" if n <= 20 or n == 29 else "NOT APPLICABLE" for n in range(1, 30)},
                         "limitations": ["Not actual evidence"]},
        "supply_chain": {"sboms": [asset], "provenance": [asset], "notices": asset, "source_distribution": [], "review_report": asset},
        "companions": {},
        "profiles": {name: copy.deepcopy({**disabled, "status": "supported", "evidence": ["AT06"]} if name == "standard" else disabled)
                     for name in ("standard", "co_loopback", "co_lan", "native_mail", "fdm", "shadybank_demo", "provider_live")},
        "previous_release": None,
    }


class BootstrapTests(unittest.TestCase):
    def test_secret_initialization_is_idempotent_and_private_values_are_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            self.assertTrue(initialize(path))
            before = path.read_bytes()
            generated = settings(path)
            self.assertRegex(generated["ADSI_ADMIN_PASSWORD"], r"^[0-9a-f]{64}$")
            self.assertRegex(generated["ADSI_DEMO_PIN"], r"^[0-9]{8}$")
            self.assertFalse(initialize(path))
            self.assertEqual(path.read_bytes(), before)
            self.assertFalse(initialize(path, {"ADSI_WEB_PORT": "28080"}))
            self.assertTrue(path.read_bytes().startswith(before))
            self.assertEqual(settings(path)["ADSI_WEB_PORT"], "28080")

    def test_profile_configuration_isolated_and_rejects_wrong_project(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = bootstrap.parser().parse_args(["config", "--project", "alpha-a", "--web-port", "28080"])
            second = bootstrap.parser().parse_args(["config", "--profile", "emu", "--project", "alpha-b"])
            _, a, _, _, _ = bootstrap.configure(root, first)
            _, b, _, overlays, _ = bootstrap.configure(root, second)
            self.assertNotEqual(a, b)
            self.assertEqual(settings(a)["ADSI_DB_VOLUME"], "alpha-a_db")
            self.assertEqual(settings(b)["ADSI_EMU_DB_VOLUME"], "alpha-b_db")
            self.assertNotEqual(settings(a)["ADSI_ADMIN_PASSWORD"], settings(b)["ADSI_ADMIN_PASSWORD"])
            self.assertEqual(overlays, ("compose.emu.yaml",))
            wrong = bootstrap.parser().parse_args(["config", "--project", "alpha-other", "--env-file", str(a)])
            with self.assertRaises(ValueError):
                bootstrap.configure(root, wrong)

    def test_lan_addresses_and_fixed_ports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = bootstrap.parser().parse_args(["config", "--profile", "co-lan", "--bind", "192.168.254.1", "--peer", "192.168.254.2"])
            _, path, port, _, _ = bootstrap.configure(root, args)
            self.assertEqual(port, "8090")
            self.assertEqual(settings(path)["ADSI_CO_LAN_PEER"], "192.168.254.2")
            for opts in (["--profile", "co-lan", "--bind", "192.168.254.1"],
                         ["--profile", "emu", "--sip-port", "5060"],
                         ["--profile", "standard", "--bind", "0.0.0.0"],
                         ["--profile", "standard", "--web-port", "70000"]):
                with self.assertRaises(ValueError):
                    bootstrap.configure(root, bootstrap.parser().parse_args(["config", *opts, "--project", "invalid"]))

    def test_source_command_builds_and_starts_named_project_without_inherited_credentials(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {"ADSI_ADMIN_PASSWORD": "unrelated", "COMPOSE_PROJECT_NAME": "other"}):
            root = Path(directory)
            args = bootstrap.parser().parse_args(["up", "--project", "fresh-source"])
            calls = []

            def invoke(argv, **kwargs):
                calls.append((argv, kwargs))
                return SimpleNamespace(stdout="v2.39.2-desktop.1\n")

            with patch("deploy.bootstrap.subprocess.run", side_effect=invoke), contextlib.redirect_stdout(io.StringIO()):
                bootstrap.run(args, root=root)
            self.assertEqual(len(calls), 4)
            self.assertEqual(calls[1][0][-2:], ["config", "-q"])
            self.assertEqual(calls[2][0][-6:], ["build", "db", "gateway", "app", "terminal-emu", "reference"])
            self.assertEqual(calls[3][0][-6:], ["up", "-d", "--no-build", "--wait", "gateway", "app"])
            self.assertNotIn("ADSI_ADMIN_PASSWORD", calls[3][1]["env"])
            self.assertNotIn("COMPOSE_PROJECT_NAME", calls[3][1]["env"])

    def test_manifest_digest_and_schema_contract(self):
        document = fixture_manifest(ROOT)
        schema = json.loads((ROOT / "docs/spec/alpha-manifest.schema.json").read_text())
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(document)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            path.write_text(json.dumps(document))
            images, tag = alpha_manifest.install_images(path, ROOT, "standard", "linux/amd64")
            self.assertEqual(tag, "v0.0.0-alpha.1")
            self.assertTrue(all("@sha256:" in value for value in images.values()))
            with self.assertRaises(ValueError):
                alpha_manifest.install_images(path, ROOT, "emu", "linux/amd64")
            with self.assertRaises(ValueError):
                alpha_manifest.install_images(path, ROOT, "standard", "linux/arm64")
            for mutation in (lambda m: m["verification"]["cases"].update(AT06="NOT APPLICABLE"),
                             lambda m: m["components"]["app"].update(digest="latest"),
                             lambda m: m["compose"]["files"].update({"compose.yaml": "b" * 64}),
                             lambda m: m["components"].pop("terminal"),
                             lambda m: m.update(release_class="coordinated")):
                invalid = copy.deepcopy(document)
                mutation(invalid)
                path.write_text(json.dumps(invalid))
                with self.assertRaises(ValueError):
                    alpha_manifest.install_images(path, ROOT, "standard", "linux/amd64")

    def test_release_bootstrap_pulls_digests_and_never_builds(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.json"
            path.write_text(json.dumps(fixture_manifest(ROOT)))
            args = bootstrap.parser().parse_args(["up", "--project", "fresh-release", "--env-file", str(Path(directory) / ".env"), "--manifest", str(path)])
            calls = []

            def invoke(argv, **kwargs):
                calls.append((argv, kwargs))
                return SimpleNamespace(stdout="linux/amd64\n" if argv[:2] == ["docker", "version"] else "v2.39.2\n")

            with patch("deploy.bootstrap.subprocess.run", side_effect=invoke), contextlib.redirect_stdout(io.StringIO()):
                bootstrap.run(args, root=ROOT)
            pulls = [argv for argv, _ in calls if argv[:2] == ["docker", "pull"]]
            self.assertTrue(pulls and all("@sha256:" in argv[-1] for argv in pulls))
            self.assertFalse(any("build" in argv for argv, _ in calls))
            self.assertIn("--no-build", calls[-1][0])

    def test_unqualified_candidate_is_distinct_from_approved_release(self):
        release = fixture_manifest(ROOT)
        document = {"candidate_version": 1, "candidate_only": True, "source_commit": release["source_commit"],
                    "profiles": ["standard"], "components": release["components"], "compose": release["compose"]}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "candidate.json"
            path.write_text(json.dumps(document))
            images, commit = alpha_manifest.candidate_images(path, ROOT, "standard", "linux/amd64")
            self.assertEqual(commit, "a" * 40)
            self.assertIn("@sha256:", images["ADSI_GATEWAY_IMAGE"])
            with self.assertRaises(ValueError):
                alpha_manifest.install_images(path, ROOT, "standard", "linux/amd64")
            with self.assertRaises(ValueError):
                alpha_manifest.candidate_images(path, ROOT, "emu", "linux/amd64")
            document["release_tag"] = "v0.0.0-alpha.1"
            path.write_text(json.dumps(document))
            with self.assertRaises(ValueError):
                alpha_manifest.candidate_images(path, ROOT, "standard", "linux/amd64")
