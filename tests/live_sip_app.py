"""Verify that a caller retains its published revision through a route change."""

import copy
import hashlib
import json
import os
import queue
import subprocess
import threading
import time
from contextlib import contextmanager
from uuid import uuid4

import httpx

from live_api import DATA, lab_value


class TerminalErrors:
    """Drain stderr while retaining a finite private tail and public categories."""
    LIMIT = 65536

    def __init__(self):
        self.lock = threading.Lock()
        self.tail = bytearray()
        self.count = 0
        self.digest = hashlib.sha256()

    def read(self, stream):
        while block := stream.read1(4096):
            with self.lock:
                self.digest.update(block)
                self.count += len(block)
                self.tail.extend(block)
                if len(self.tail) > self.LIMIT:
                    del self.tail[:-self.LIMIT]

    def snapshot(self):
        with self.lock:
            tail = bytes(self.tail)
            lower = tail.lower()
            markers = {"container_create": b"creating", "container_created": b"created",
                       "container_start": b"starting", "container_started": b"started",
                       "image_pull": b"pulling", "docker_connect": b"cannot connect",
                       "dns": b"name resolution", "permission": b"permission denied",
                       "pjsip": b"pjsip", "runtime_create": b"oci runtime", "memory": b"out of memory"}
            return {"stream_bytes": self.count, "stream_sha256": self.digest.hexdigest(),
                    "retained_bytes": len(tail), "truncated": self.count > len(tail),
                    "categories_in_retained_tail": [name for name, marker in markers.items() if marker in lower]}, tail


def container_states(identifiers):
    """Inspect only selected state fields, excluding environment and raw errors."""
    if not identifiers or len(identifiers) > 4:
        return {"capture_error": "invalid_inventory"}
    template = '{"name":{{json .Name}},"image":{{json .Config.Image}},"state":{{json .State}},"project":{{json (index .Config.Labels "com.docker.compose.project")}}}'
    try:
        result = subprocess.run(["docker", "inspect", "--format", template, *identifiers],
                                capture_output=True, timeout=5, check=False)
        if result.returncode:
            return {"inspect_returncode": result.returncode}
        if len(result.stdout) > 65536:
            return {"capture_error": "state_output_bound"}
        rows = []
        for line in result.stdout.splitlines():
            value = json.loads(line)
            state = value["state"]
            health = state.get("Health")
            health_summary = {"configured": False}
            if health is not None:
                health_summary = {"configured": True, "capture_error": "invalid_health_state"}
                if isinstance(health, dict) and health.get("Status") in ("starting", "healthy", "unhealthy") and \
                        type(health.get("FailingStreak")) is int and health["FailingStreak"] >= 0:
                    health_summary = {"configured": True, "status": health["Status"],
                                      "failing_streak": health["FailingStreak"]}
            rows.append({"name": value["name"], "image": value["image"], "project": value["project"],
                         "health": health_summary,
                         "state": {key: state[key] for key in
                                   ("Status", "Running", "ExitCode", "OOMKilled", "StartedAt", "FinishedAt")}})
        return {"containers": rows}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as error:
        return {"capture_error": type(error).__name__}


def terminal_configuration():
    """Resolve the same bare Compose invocation without retaining credentials."""
    try:
        result = subprocess.run(["docker", "compose", "--profile", "verify", "config", "--format", "json"],
                                capture_output=True, timeout=5, check=False)
        if result.returncode:
            return {"config_returncode": result.returncode}
        if len(result.stdout) > 1024 * 1024:
            return {"capture_error": "configuration_output_bound"}
        value = json.loads(result.stdout)
        service = value["services"]["terminal-emu"]
        return {"project": value["name"], "terminal_image": service["image"],
                "terminal_networks": sorted(service.get("networks", {}))}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError) as error:
        return {"capture_error": type(error).__name__}


class TerminalCall:
    def __init__(self, extension, synthetic_caller=None, resident_state=None):
        self.messages = queue.Queue()
        self.started = threading.Event()
        self.finished = threading.Event()
        self.trace = []
        self.reader_error = None
        self.errors = TerminalErrors()
        self.selection = {"project": os.environ.get("COMPOSE_PROJECT_NAME"),
                          "terminal_image": os.environ.get("ADSI_TERMINAL_IMAGE")}
        self.name = "coinline-adsi-test-" + uuid4().hex[:12]
        self.process = subprocess.Popen(
            ["docker", "compose", "--profile", "verify", "run", "--name", self.name, "--rm", "-T",
             "--no-deps", "-e", "ADSI_EMULATOR_TEST_READY=1",
             *(["-e", f"ADSI_EMULATOR_CALLER_ID={synthetic_caller}"] if synthetic_caller else []),
             *(["-e", f"ADSI_FDM_STATE_FILE={resident_state}"] if resident_state else []),
             "terminal-emu", "gateway", *(["launch"] if resident_state else ["interactive", extension])],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self.errors.read, args=(self.process.stderr.buffer,), daemon=True).start()

    def _read(self):
        try:
            for line in self.process.stdout:
                if line.lstrip().startswith("{"):
                    message = json.loads(line)
                    if message.get("event") == "call_start":
                        self.started.set()
                        continue
                    self.trace.append(message)
                    self.messages.put(message)
        except (UnicodeError, ValueError) as error:
            self.reader_error = type(error).__name__
        finally:
            self.finished.set()
            self.messages.put({})

    def diagnostics(self):
        stderr, _ = self.errors.snapshot()
        return {"call_start_observed": self.started.is_set(), "stdout_closed": self.finished.is_set(),
                "reader_error_type": self.reader_error, "process_returncode": self.process.poll(),
                "stderr": stderr, "selection_at_start": self.selection,
                "resolved_configuration": terminal_configuration(), "terminal": container_states([self.name])}

    def display(self, expected, timeout=12, *, lines=None):
        startup_deadline = time.monotonic() + 60
        while not self.started.wait(.2):
            if self.finished.is_set():
                raise AssertionError("SIP terminal exited before starting the call.")
            if time.monotonic() >= startup_deadline:
                raise AssertionError("SIP terminal did not start within the container startup bound.")
        # Keep the original display and on-wire deadlines, beginning after the
        # terminal has finished its container and SIP endpoint initialization.
        until = time.monotonic() + timeout
        while True:
            try:
                message = self.messages.get(timeout=max(0, until - time.monotonic()))
            except queue.Empty as error:
                raise AssertionError(f"Missing screen {expected}. Terminal trace: {self.trace}") from error
            if not message:
                raise AssertionError("Call ended before expected screen.")
            if message.get("valid") and message["line"] == expected and (lines is None or message["lines"] == lines):
                return

    def press(self, value):
        self.process.stdin.write(value + "\n")
        self.process.stdin.flush()


@contextmanager
def terminal(extension="6501", synthetic_caller=None, resident_state=None):
    call = TerminalCall(extension, synthetic_caller, resident_state)
    try:
        yield call
    finally:
        if call.process.poll() is None:
            try:
                call.press("hangup")
                call.process.wait(timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                subprocess.run(["docker", "stop", "--time", "1", call.name],
                               timeout=8, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


@contextmanager
def provider_override(client, **updates):
    original = client.get("/providers").raise_for_status()
    value = original.json()["value"]
    settings = {**value, **updates}
    current = client.put("/providers", json=settings, headers={"If-Match": original.headers["etag"]}).raise_for_status()
    try:
        yield
    finally:
        client.put("/providers", json=value, headers={"If-Match": current.headers["etag"]}).raise_for_status()


def verify_revision(client):
    with provider_override(client, regional=False, sites={}, prefixes={}):
        active = client.get("/routes").raise_for_status().json()[0]["revision_id"]
        original = next(item["id"] for item in client.get("/apps").raise_for_status().json()
                        if any(revision["id"] == active for revision in
                               client.get(f"/apps/{item['id']}/revisions").raise_for_status().json()))
        replacement = copy.deepcopy(DATA)
        replacement["nodes"][0]["lines"][0] = "REVISION B"
        with terminal() as first:
            first.display("COINLINE INFOLINE")
            response = client.post("/apps", json={"name": "SIP verification", "graph": replacement}).raise_for_status()
            other = f"/apps/{response.json()['id']}"
            try:
                client.post(other + "/revisions", headers={"If-Match": response.headers["etag"]},
                            json={"routes": ["infoline"]}).raise_for_status()
                with terminal() as later:
                    later.display("REVISION B")
                    time.sleep(0.8)
                    first.press("2")
                    first.display("WEATHER")
                    time.sleep(0.8)
                    first.press("1")
                    first.display("DEMO WEATHER")
                    time.sleep(0.8)
                    later.press("0")
                    first.press("0")
                    first.display("WEATHER")
                    time.sleep(0.8)
                    first.press("0")
                    first.display("COINLINE INFOLINE")
                    time.sleep(0.8)
                    first.press("0")
                    assert later.process.wait(timeout=10) == 0
                    assert first.process.wait(timeout=10) == 0
            finally:
                client.post(f"/apps/{original}/activate",
                            json={"revision": active, "routes": ["infoline"]}).raise_for_status()
                client.post(other + "/archive", json={"disable_routes": False}).raise_for_status()


def main():
    root = f"http://127.0.0.1:{lab_value('ADSI_WEB_PORT', '8080')}/api/v1"
    with httpx.Client(base_url=root, timeout=8, headers={"X-Coinline-CSRF": "request"}, trust_env=False) as client:
        client.post("/session", json={"password": lab_value("ADSI_ADMIN_PASSWORD")}).raise_for_status()
        verify_revision(client)
        # Select from a local synthetic prefix mapping. This tests SIP caller ID even with live feeds disabled.
        with provider_override(client, regional=False,
                               sites={"test-site": {"place": "Test", "province": "NL", "code": "s0000001", "zone": "America/St_Johns"}},
                               prefixes={"289555": "test-site"}):
            with terminal(synthetic_caller="2895550100") as call:
                call.display("COINLINE INFOLINE")
                time.sleep(0.8)
                call.press("2")
                call.display("WEATHER")
                time.sleep(0.8)
                call.press("1")
                call.display("Weather for Test?")
    print("Verified revision pinning across two real SIP calls.")
    print("Verified authenticated synthetic caller ID and prefix-based location suggestion.")


if __name__ == "__main__":
    main()
