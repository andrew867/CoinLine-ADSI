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


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--cycles", type=int, choices=range(1, 21), default=8)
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
        # No configuration or credentials are printed. The app log is limited
        # to categorized connection messages, and no other stack is inspected.
        try:
            logs = command("logs", "--tail=60", "app", capture=True)
            output = logs.stdout + logs.stderr
            for line in output.splitlines():
                if "ARI unavailable" in line or "Gateway prompt preparation failed" in line or "Gateway task stopped" in line:
                    print(line, flush=True)
            command("exec", "-T", "gateway", "asterisk", "-C", "/run/asterisk/asterisk.conf", "-rx", "ari show apps")
            command("exec", "-T", "gateway", "asterisk", "-C", "/run/asterisk/asterisk.conf", "-rx", "core show channels count")
            command("exec", "-T", "app", "python", "-c", """
import os, httpx
try:
    r = httpx.get(os.environ['ADSI_ARI_URL'].rstrip('/') + '/ari/channels',
                  auth=('coinline', os.environ['ADSI_ARI_PASSWORD']), timeout=2, trust_env=False)
    print('ARI REST status:', r.status_code)
except (httpx.HTTPError, OSError) as e:
    print('ARI REST unavailable:', type(e).__name__)
""")
        except (subprocess.SubprocessError, OSError):
            print("Could not collect isolated gateway CLI diagnostics.", flush=True)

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
