"""Stop and restore only a selected synthetic gateway and verify real call recovery."""

import argparse
import os
import subprocess
import time

import httpx

from candidate_diagnostics import collect
from live_api import lab_value
from live_sip_app import terminal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    assert args.project == os.environ.get("COMPOSE_PROJECT_NAME"), "Select an explicit disposable project."
    compose = ["docker", "compose", "-p", args.project, "--profile", "verify"]
    def run(*args):
        return subprocess.run([*compose, *args], capture_output=True, text=True, check=True, timeout=90).stdout.strip()
    app, gateway, db = (run("ps", "-q", service) for service in ("app", "gateway", "db"))
    port = lab_value("ADSI_WEB_PORT", "8080")
    run("exec", "-T", "app", "python", "-c", "import os; assert os.getenv('ADSI_SHADYBANK_MODE')!='live' and all(os.getenv(k,'0')!='1' for k in ('ADSI_PRIVATE_BALANCES','ADSI_LOCAL_PRIVATE_CALLS','ADSI_LOCAL_BANK_ENROLLMENT'))")
    with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=3, trust_env=False) as client:
        def wait_ready(value, timeout):
            end = time.monotonic() + timeout
            while True:
                response = client.get("/health")
                assert client.get("/live").json() == {"alive": True}
                if response.status_code == (200 if value else 503) and response.json() == {"ready": value}:
                    return
                assert time.monotonic() < end, "Gateway readiness did not recover within bound."
                time.sleep(.2)
        wait_ready(True, 10)
        try:
            with terminal("6501") as call:
                call.display("COINLINE INFOLINE")
                run("stop", "gateway")
                wait_ready(False, 10)
                # RTP peer eventually observes the gateway loss or is torn down
                # by the context manager; no old input can survive recovery.
        finally:
            run("start", "--wait", "gateway")
        try:
            wait_ready(True, 20)
            assert run("ps", "-q", "app") == app and run("ps", "-q", "gateway") == gateway and run("ps", "-q", "db") == db
            with terminal("6501") as call:
                call.display("COINLINE INFOLINE")
                time.sleep(.8)
                call.press("0")
                assert call.process.wait(timeout=20) == 0
        except Exception:
            collect(compose, dict(os.environ), port)
            raise
    print("Verified active-call gateway stop, readiness/liveness, same-container restart and recovered InfoLine call.")


if __name__ == "__main__":
    main()
