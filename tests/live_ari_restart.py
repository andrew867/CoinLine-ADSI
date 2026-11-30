"""Exercise ARI reconnect across real app recreations in a disposable lab."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import httpx

from live_api import lab_value
from live_sip_app import terminal
from candidate_diagnostics import collect


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--cycles", type=int, choices=range(1, 21), default=8)
    parser.add_argument("--dtmf-condition", choices=('original', 'matched-observer', 'matched-control'))
    parser.add_argument("--observer-reports", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", args.project):
        parser.error("Supply a named disposable Compose project.")
    os.environ["COMPOSE_PROJECT_NAME"] = args.project
    compose = ["docker", "compose", "-p", args.project, "--profile", "verify"]

    def command(*args, mode=None, capture=False):
        env = dict(os.environ)
        if mode is not None:
            env["ADSI_SHADYBANK_MODE"] = mode
        return subprocess.run([*compose, *args], cwd=ROOT, env=env, text=True,
                              capture_output=capture, check=True, timeout=120)

    port = lab_value("ADSI_WEB_PORT", "8080")
    assert command("port", "app", "8080", capture=True).stdout.strip() == f"127.0.0.1:{port}"
    command("exec", "-T", "app", "python", "-c",
            "import os; assert all(os.getenv(k,'0')!='1' for k in "
            "('ADSI_PRIVATE_BALANCES','ADSI_LOCAL_PRIVATE_CALLS','ADSI_LOCAL_BANK_ENROLLMENT')); "
            "assert os.getenv('ADSI_SHADYBANK_MODE')!='live'")

    def identifier(service):
        return command("ps", "-q", service, capture=True).stdout.strip()

    gateway, database = identifier("gateway"), identifier("db")
    assert gateway and database and identifier("app")

    def call():
        with terminal("6501") as handset:
            handset.display("COINLINE INFOLINE")
            time.sleep(.8)
            handset.press("0")
            assert handset.process.wait(timeout=20) == 0

    def diagnostics():
        try:
            collect(compose, dict(os.environ), port)
        except Exception as error:
            print(f"Isolated categorical diagnostics unavailable ({type(error).__name__}).", flush=True)

    root = f"http://127.0.0.1:{port}"
    with httpx.Client(base_url=root, timeout=3, trust_env=False) as client:
        assert client.get("/health").json() == {"ready": True}
        call()
        # The previously observed CI failure occurred following this banking workflow.
        subprocess.run([sys.executable, str(ROOT / "tests/live_balance_demo.py")], cwd=ROOT, check=True, timeout=180)
        for cycle in range(args.cycles):
            mode = "demo" if cycle % 2 == 0 else "disabled"
            previous = identifier("app")
            try:
                if args.dtmf_condition:
                    options = ["--condition", args.dtmf_condition]
                    if args.observer_reports:
                        options += ["--report", str(args.observer_reports / f"observer-{cycle+1:02}.json")]
                    subprocess.run([sys.executable, str(ROOT / "tests/live_dtmf.py"), *options], cwd=ROOT,
                                   check=True, timeout=120)
                command("up", "-d", "--no-deps", "--no-build", "--force-recreate", "--wait", "app", mode=mode)
                assert identifier("app") != previous
                assert identifier("gateway") == gateway and identifier("db") == database
                response = client.get("/health")
                assert response.status_code == 200 and response.json() == {"ready": True}
                call()
                print(f"ARI restart {cycle+1}/{args.cycles}: {mode}, ready, actual InfoLine call passed.", flush=True)
            except (AssertionError, subprocess.SubprocessError, httpx.HTTPError):
                diagnostics()
                raise

    # Leave the disposable stack in its ordinary disabled-bank mode.
    command("up", "-d", "--no-deps", "--no-build", "--wait", "app", mode="disabled")
    call()
    print("ARI recreation and recovered InfoLine calls passed; gateway and DB preserved.", flush=True)


if __name__ == "__main__":
    main()
