"""Run the standard live verification suite against immutable candidate images."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.alpha_manifest import candidate_images, sha256
from deploy.bootstrap import isolated_environment
from deploy.init_lab import settings
from candidate_diagnostics import collect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--project", required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--web-port", default="8080")
    parser.add_argument("--sip-port", default="5060")
    parser.add_argument("--terminal-port", default="8091")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--browser", action="store_true")
    parser.add_argument("--ari-diagnostic-image", help="Local optional gdb helper used only on failure")
    parser.add_argument("--external-bank-source", type=Path, help="Exact released source for isolated external synthetic bank qualification")
    args = parser.parse_args()
    envfile = args.env_file.resolve()
    candidate = args.candidate.resolve()
    if args.report.exists() or envfile.exists():
        parser.error("Use a new report and fresh disposable lab configuration.")
    platform = subprocess.check_output(["docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}}"], text=True).strip()
    images, commit = candidate_images(candidate, ROOT, "standard", platform)
    if subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() != commit:
        parser.error("Verify with the same source revision that built the candidate.")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip():
        parser.error("Commit the verification source before candidate testing.")
    document = json.loads(candidate.read_text(encoding="utf-8"))
    if set(document["profiles"]) != {"standard"}:
        parser.error("This runner verifies the standard profile only.")
    report = {"candidate_only": True, "source_commit": commit, "candidate_sha256": sha256(candidate),
              "platform": platform, "components": {name: value["digest"] for name, value in document["components"].items()},
              "profile": "standard", "results": {}, "limitations": ["Not an approved release or complete AT gate report."]}
    env = isolated_environment()
    compose = ["docker", "compose", "--profile", "verify"]
    assets = [document["source_bundle"], *(asset for inventory in document["runtime_inventory"].values() for asset in inventory),
              *(value["module_inventory"] for value in document["components"].values() if "module_inventory" in value)]
    for asset in assets:
        path = candidate.parent / asset["name"]
        if path.name != asset["name"] or not path.is_file() or sha256(path) != asset["sha256"]:
            parser.error("Missing or mismatched candidate source or inventory asset.")
    report["results"]["artifact_identity"] = "PASS"

    def step(name, command, *, cwd=ROOT, inputs=None, override=None):
        print(f"Candidate verification: {name}", flush=True)
        try:
            subprocess.run(command, cwd=cwd, env={**env, **(override or {})}, input=inputs, check=True)
        except (OSError, subprocess.CalledProcessError):
            report["results"][name] = "FAIL"
            if "COMPOSE_PROJECT_NAME" in env:
                try:
                    report["failure_diagnostics"] = collect(compose, env, args.web_port)
                except Exception as error:
                    report["failure_diagnostics"] = {"unavailable": type(error).__name__}
            raise
        report["results"][name] = "PASS"

    def python(name, script, *options, **kwargs):
        step(name, [sys.executable, str(ROOT / "tests" / script), *options], **kwargs)

    def verify_services():
        for service, variable in (("app", "ADSI_APP_IMAGE"), ("gateway", "ADSI_GATEWAY_IMAGE"),
                                  ("db", "ADSI_POSTGRES_IMAGE"), ("reference", "ADSI_REFERENCE_IMAGE")):
            identifier = subprocess.check_output([*compose, "ps", "-q", service], cwd=ROOT, env=env, text=True).strip()
            actual = subprocess.check_output(["docker", "inspect", "--format", "{{.Config.Image}}", identifier], text=True).strip()
            if actual != images[variable]:
                raise AssertionError(f"Candidate image changed for {service}.")

    try:
        if sys.platform.startswith('linux'):
            python("handset_process_lifecycle", "live_view_lifecycle.py", "--output", str(candidate.parent / "view-lifecycle"))
        else:
            report['platform_specific_checks'] = {'handset_process_lifecycle': {
                'status': 'NOT APPLICABLE', 'reason': 'Linux /proc process-ownership regression; '
                'the actual host bootstrap, SIP, restart and listener-closure workflow is still required.'}}
        python("fresh_bootstrap_and_restart", "live_bootstrap.py", "--candidate", str(candidate), "--project", args.project,
               "--env-file", str(envfile), "--web-port", args.web_port, "--sip-port", args.sip_port,
               "--terminal-port", args.terminal_port)
        env.update(settings(envfile))
        env.update(images)
        if args.ari_diagnostic_image:
            env["ADSI_ARI_DIAGNOSTIC_IMAGE"] = args.ari_diagnostic_image
        env.update(ADSI_ENV_FILE=str(envfile), COMPOSE_PROJECT_NAME=args.project, COMPOSE_ENV_FILES=str(envfile),
                   COMPOSE_FILE=str(ROOT / "compose.yaml"), PYTHONPATH=str(ROOT / "service"))
        step("reference_start", [*compose, "up", "-d", "--no-build", "--wait", "reference"])
        verify_services()
        python("bounded_service_logging", "live_logging.py", "--image", images['ADSI_APP_IMAGE'],
               "--project", args.project, "--output", str(candidate.parent / "logging"))
        python("kerberos_runtime", "check_kerberos_runtime.py", "--candidate", str(candidate),
               "--output", str(candidate.parent / "kerberos-runtime.json"), "--project", args.project)
        step("module_inventory", ["sh", "tests/check-modules.sh"])
        python("pcm_vectors", "check_pcm.py")
        fixture_directory = candidate.parent / "long-frame"
        fixture_directory.mkdir()
        python("long_pcm_fixture", "alpha_pcm_fixture.py", "--output", str(fixture_directory), "--verify")
        step("native_asterisk_comparison", ["sh", "tests/smoke.sh"])
        python("admission", "check_admission.py")
        python("dtmf", "live_dtmf.py")
        python("console_api", "live_api.py")
        python("published_revision", "live_sip_app.py")
        python("database_stop_restore", "live_readiness.py", "--project", args.project)
        python("gateway_stop_restore", "live_gateway_readiness.py", "--project", args.project)
        step("shadybank_demo_start", [*compose, "up", "-d", "--no-deps", "--no-build", "--wait", "app"],
             override={"ADSI_SHADYBANK_MODE": "demo"})
        step("shadybank_lockout", [*compose, "exec", "-T", "app", "python", "-"],
             inputs=(ROOT / "tests/check_shadybank_lockout.py").read_bytes())
        python("shadybank_demo", "live_shadybank.py")
        python("extra_services", "live_extra_services.py")
        step("resident_start", [*compose, "up", "-d", "--no-deps", "--no-build", "--wait", "app"],
             override={"ADSI_FDM_ENABLE": "1"})
        python("resident_persistence", "live_resident.py")
        python("load_100_calls", "load_lab.py")
        python("concurrent_capacity", "live_capacity.py")
        python("ari_recreation", "live_ari_restart.py", "--project", args.project, "--cycles", "8", "--observe-dtmf")
        if args.external_bank_source:
            python("external_synthetic_bank", "live_shadybank_external.py", "--candidate", str(candidate),
                   "--project", args.project, "--env-file", str(envfile),
                   "--bank-source", str(args.external_bank_source.resolve()), "--output", str(candidate.parent / "external-bank"))
        else:
            report["limitations"].append("Released external synthetic bank service not selected.")
        if args.browser:
            step("browser_console", ["npx.cmd" if os.name == "nt" else "npx", "playwright", "test"], cwd=ROOT / "web")
        else:
            report["limitations"].append("Browser console test not selected.")
        python("encrypted_recovery_and_canary", "live_recovery.py", "--candidate", str(candidate), "--project", args.project,
               "--env-file", str(envfile), "--output", str(candidate.parent / "recovery"),
               *(["--browser"] if args.browser else []))
        verify_services()
        report["results"]["final_image_identity"] = "PASS"
    finally:
        with args.report.open("x", encoding="utf-8", newline="\n") as output:
            json.dump(report, output, indent=2, sort_keys=True)
            output.write("\n")


if __name__ == "__main__":
    main()
