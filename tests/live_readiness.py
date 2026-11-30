"""Stop and restore the database in an explicitly selected disposable Compose lab."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import httpx

from live_api import lab_value


ROOT = Path(__file__).resolve().parents[1]


def eventually(check, *, timeout):
    deadline = time.monotonic() + timeout
    while not check():
        if time.monotonic() >= deadline:
            raise AssertionError("Readiness state did not change within the test bound.")
        time.sleep(.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Name of the disposable synthetic lab to interrupt")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", args.project):
        parser.error("Supply an explicit Compose project name.")
    environment = dict(os.environ, COMPOSE_PROJECT_NAME=args.project)
    compose = ["docker", "compose", "-p", args.project, "--profile", "verify"]

    def command(*args, capture=False):
        return subprocess.run([*compose, *args], cwd=ROOT, env=environment, check=True,
                              text=True, capture_output=capture, timeout=90)

    def inspect(identifier, field):
        # Docker Desktop's host CLI can be slow under load; the independent
        # HTTP probe and application's readiness timeout remain unchanged.
        return subprocess.check_output(["docker", "inspect", "--format", field, identifier],
                                       text=True, timeout=30).strip()

    app_id = command("ps", "-q", "app", capture=True).stdout.strip()
    db_id = command("ps", "-q", "db", capture=True).stdout.strip()
    assert app_id and db_id, "Start the named disposable lab before running this test."
    for identifier in (app_id, db_id):
        assert inspect(identifier, '{{index .Config.Labels "com.docker.compose.project"}}') == args.project
    port = lab_value("ADSI_WEB_PORT", "8080")
    assert command("port", "app", "8080", capture=True).stdout.strip() == f"127.0.0.1:{port}", "Use the selected lab's loopback web port."
    command("exec", "-T", "app", "python", "-c",
            "import os; assert all(os.getenv(k,'0')!='1' for k in "
            "('ADSI_PRIVATE_BALANCES','ADSI_LOCAL_PRIVATE_CALLS','ADSI_LOCAL_BANK_ENROLLMENT')); "
            "assert os.getenv('ADSI_SHADYBANK_MODE')!='live'")

    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=3, trust_env=False) as client:
        def state(expected):
            response = client.get("/health")
            liveness = client.get("/live")
            assert liveness.status_code == 200 and liveness.json() == {"alive": True}
            return response.status_code == (200 if expected else 503) and response.json() == {"ready": expected}

        def lab_call():
            result = command("run", "--rm", "-T", "--no-deps", "terminal-emu", "gateway", "lab", capture=True)
            rows = [json.loads(line) for line in result.stdout.splitlines() if line.startswith("{")]
            assert rows and rows[-1].get("passed") is True

        eventually(lambda: state(True), timeout=10)
        lab_call()
        try:
            command("stop", "db")
            assert inspect(db_id, "{{.State.Status}}") == "exited"
            eventually(lambda: state(False), timeout=6)
            print("Database stopped: readiness 503, liveness 200.", flush=True)
            eventually(lambda: inspect(app_id, "{{.State.Health.Status}}") == "unhealthy", timeout=50)
            assert state(False), "The HTTP endpoint must remain degraded while the database is stopped."
            print("Compose marks the app unhealthy while PostgreSQL is unavailable.", flush=True)
        finally:
            command("up", "-d", "--no-build", "--wait", "db")

        eventually(lambda: state(True), timeout=20)
        eventually(lambda: inspect(app_id, "{{.State.Health.Status}}") == "healthy", timeout=20)
        assert command("ps", "-q", "app", capture=True).stdout.strip() == app_id, "Recovery must not require an app restart."
        lab_call()
        print("Database restored: readiness and Compose health recovered; real LAB calls before and after passed.", flush=True)

    # Exercise database-backed application routing and demo banking after the dependency returns.
    for script in ("live_sip_app.py", "live_balance_demo.py"):
        subprocess.run([sys.executable, str(ROOT / "tests" / script)], cwd=ROOT, env=environment, check=True, timeout=180)


if __name__ == "__main__":
    main()
