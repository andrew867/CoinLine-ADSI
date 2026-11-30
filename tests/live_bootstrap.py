"""Verify source bootstrap, browser SIP handset and retained state in an isolated lab."""

import argparse
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.init_lab import settings
from deploy.alpha_manifest import candidate_images


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--web-port", required=True)
    parser.add_argument("--sip-port", required=True)
    parser.add_argument("--terminal-port", required=True)
    parser.add_argument("--existing", action="store_true", help="Verify an already bootstrapped disposable project")
    parser.add_argument("--candidate", type=Path, help="Install the unqualified candidate by digest instead of building")
    args = parser.parse_args()
    envfile = args.env_file.resolve()
    options = ["--project", args.project, "--env-file", str(envfile), "--web-port", args.web_port,
               "--sip-port", args.sip_port, "--terminal-port", args.terminal_port]
    if args.candidate:
        options.extend(("--candidate", str(args.candidate.resolve())))
    prefix = [sys.executable, str(ROOT / "deploy/bootstrap.py")]
    compose = ["docker", "compose", "--project-name", args.project, "--env-file", str(envfile), "-f", "compose.yaml"]

    def boot():
        subprocess.run([*prefix, "up", *options], cwd=ROOT, check=True)

    if not args.existing:
        assert not envfile.exists(), "Fresh bootstrap requires an unused environment file."
        boot()
    initial = envfile.read_bytes()
    config = settings(envfile)
    assert config["ADSI_BOOTSTRAP_PROJECT"] == args.project
    assert config["ADSI_BOOTSTRAP_PROFILE"] == "standard"

    def routes():
        with httpx.Client(base_url=f"http://127.0.0.1:{args.web_port}", timeout=10, trust_env=False,
                          headers={"X-Coinline-CSRF": "request"}) as client:
            assert client.get("/health").json() == {"ready": True}
            assert client.get("/").status_code == 200
            client.post("/api/v1/session", json={"password": config["ADSI_ADMIN_PASSWORD"]}).raise_for_status()
            return client.get("/api/v1/routes").raise_for_status().json()

    original_routes = routes()

    def verify_images():
        if not args.candidate:
            return
        platform = subprocess.check_output(["docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}}"], text=True).strip()
        images, _ = candidate_images(args.candidate, ROOT, "standard", platform)
        for service, variable in (("app", "ADSI_APP_IMAGE"), ("gateway", "ADSI_GATEWAY_IMAGE"), ("db", "ADSI_POSTGRES_IMAGE")):
            identifier = subprocess.check_output([*compose, "ps", "-q", service], cwd=ROOT, text=True).strip()
            actual = subprocess.check_output(["docker", "inspect", "--format", "{{.Config.Image}}", identifier], text=True).strip()
            assert actual == images[variable], f"{service} did not start from the candidate digest."

    verify_images()

    def verify_handset():
        # Own the entire subprocess group so teardown cannot leave a view or
        # terminal controller from this test running in the background.
        group = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        process = subprocess.Popen([*prefix, "view", *options], cwd=ROOT, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, **group)
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{args.terminal_port}", timeout=3, trust_env=False,
                              headers={"X-Coinline-Terminal": "local"}) as client:
                deadline = time.monotonic() + 60
                while True:
                    try:
                        if client.get("/").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    assert process.poll() is None and time.monotonic() < deadline, "Local handset controller did not start."
                    time.sleep(.5)

                def wait_view(predicate):
                    end = time.monotonic() + 45
                    while time.monotonic() < end:
                        state = client.get("/state").raise_for_status().json()
                        if predicate(state):
                            return
                        assert state["status"] != "Call failed", "Actual SIP handset reported failure."
                        time.sleep(.2)
                    raise AssertionError("Expected actual handset state did not arrive.")

                def press(value):
                    time.sleep(.8)
                    client.post("/press", json={"value": value}).raise_for_status()

                client.post("/dial", json={"value": "6501"}).raise_for_status()
                wait_view(lambda state: "COINLINE INFOLINE" in state["lines"])
                press("1")
                wait_view(lambda state: any("NEWS" in line.upper() for line in state["lines"]))
                press("0")
                wait_view(lambda state: "COINLINE INFOLINE" in state["lines"])
                press("0")
                wait_view(lambda state: state["status"] == "Call ended" and not any(state["keys"]))
        finally:
            if process.poll() is None:
                if os.name == "nt":
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    process.wait(timeout=10)
            # Probe the TCP listener, not HTTP response timing. Windows can
            # report a connection timeout instead of immediate refusal when
            # the listener has closed; a successful connection is a failure.
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.settimeout(2)
                assert probe.connect_ex(("127.0.0.1", int(args.terminal_port))) != 0, "The handset controller still listens after teardown."

    verify_handset()
    subprocess.run([*compose, "stop", "app", "gateway", "db"], cwd=ROOT, check=True)
    boot()
    assert envfile.read_bytes() == initial, "Bootstrap changed existing credentials or configuration."
    assert routes() == original_routes, "Published route changed after restart."
    verify_images()
    verify_handset()
    print("Verified source bootstrap, actual browser SIP navigation, restart, unchanged generated settings and published route.")


if __name__ == "__main__":
    main()
