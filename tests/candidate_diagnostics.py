"""Read-only, categorical diagnostics for a disposable Compose candidate."""

import json
from pathlib import Path
import re
import subprocess

import httpx


ROOT = Path(__file__).resolve().parents[1]
PROBE = """
import asyncio, os, httpx, socket, json
from coinline_adsi.store import Store
async def main():
    result = {}
    try:
        result['database_ready'] = await Store().ready()
    except Exception as error:
        result['database_error'] = type(error).__name__
    try:
        socket.getaddrinfo('gateway',8088)
        result['gateway_dns'] = True
    except OSError:
        result['gateway_dns'] = False
    try:
        async with httpx.AsyncClient(auth=('coinline',os.environ['ADSI_ARI_PASSWORD']),timeout=2,trust_env=False) as client:
            base = os.environ['ADSI_ARI_URL'].rstrip('/') + '/ari/'
            # res_ari_applications is intentionally absent from the minimal
            # gateway. CLI registration is observed separately; a 404 from
            # that unbuilt REST resource would not diagnose a lost app.
            for path in ('channels',):
                result['ari_' + path.split('/')[0]] = (await client.get(base + path)).status_code
    except (OSError,httpx.HTTPError) as error:
        result['ari_error'] = type(error).__name__
    print(json.dumps(result))
asyncio.run(main())
"""
LOG_PATTERNS = {
    "ari_unavailable": re.compile(r"ARI unavailable \(([A-Za-z]+)\) phase=([a-z]+)"),
    "prompt_preparation": re.compile(r"Gateway prompt preparation failed \(([A-Za-z]+)\)"),
    "gateway_task_stopped": re.compile(r"Gateway task stopped \(([A-Za-z ]+)\)"),
    "startup_failed": re.compile(r"Application startup failed"),
    "schema_startup_failed": re.compile(r"Database schema is unavailable or incompatible with this application"),
}


def stack_functions(output):
    """Keep call order without arguments, addresses, thread IDs or source paths."""
    stacks = []
    current = None
    for line in output.splitlines():
        if re.match(r"^Thread \d+\b", line):
            current = []
            stacks.append(current)
        match = re.match(r"^#\d+\s+(?:0x[0-9a-fA-F]+ in )?([A-Za-z_][A-Za-z0-9_:]*|\?\?)\s*\(", line)
        if match:
            if current is None:
                current = []
                stacks.append(current)
            current.append(match[1])
    return [stack for stack in stacks if stack]


def collect(compose, env, web_port):
    report = {"http": {}, "containers": {}, "app_log_categories": {}, "gateway_cli": {}}

    def run(*args, direct=False):
        try:
            result = subprocess.run([*([] if direct else compose), *args], cwd=ROOT, env=env, text=True,
                                    capture_output=True, timeout=15, check=True)
            return result.stdout
        except (OSError, subprocess.SubprocessError):
            return None

    with httpx.Client(base_url=f"http://127.0.0.1:{web_port}", timeout=3, trust_env=False) as client:
        for url in ("/live", "/health"):
            try:
                report["http"][url] = client.get(url).status_code
            except httpx.HTTPError as error:
                report["http"][url] = type(error).__name__
    for service in ("app", "gateway", "db"):
        identifier = run("ps", "-aq", service)
        if not identifier or not identifier.strip():
            continue
        state = run("docker", "inspect", "--format", "{{json .State}}", identifier.strip(), direct=True)
        if state:
            state = json.loads(state)
            report["containers"][service] = {"status": state["Status"], "exit_code": state["ExitCode"],
                                              "oom_killed": state["OOMKilled"], "health": state.get("Health", {}).get("Status")}
        if service == "gateway" and env.get("ADSI_ARI_DIAGNOSTIC_IMAGE"):
            stacks = run("docker", "run", "--rm", "--network", "none", "--pid", f"container:{identifier.strip()}",
                         "--cap-add", "SYS_PTRACE", "--security-opt", "seccomp=unconfined", env["ADSI_ARI_DIAGNOSTIC_IMAGE"],
                         "-nx", "-q", "-batch", "-iex", "set auto-load off",
                         "-ex", "set print frame-arguments none", "-ex", "set sysroot /proc/1/root",
                         "-ex", "attach 1", "-ex", "thread apply all bt 30", "-ex", "detach", direct=True)
            if stacks:
                # Retain only function names, never raw arguments, memory or
                # container paths. An absent symbol is not evidence of absence.
                report["gateway_stack_functions"] = stack_functions(stacks) or "unavailable"
            else:
                report["gateway_stack_functions"] = "unavailable"
    logs = run("logs", "--no-color", "--tail=100", "app") or ""
    for category, pattern in LOG_PATTERNS.items():
        matches = [list(match.groups()) for match in pattern.finditer(logs)]
        if matches:
            report["app_log_categories"][category] = matches
    apps = run("exec", "-T", "gateway", "asterisk", "-C", "/run/asterisk/asterisk.conf", "-rx", "ari show apps")
    if apps is not None:
        report["gateway_cli"]["coinline_registered"] = "coinline" in apps.split()
    channels = run("exec", "-T", "gateway", "asterisk", "-C", "/run/asterisk/asterisk.conf", "-rx", "core show channels count")
    if channels is not None:
        match = re.search(r"(\d+) active channels?", channels)
        if match:
            report["gateway_cli"]["active_channels"] = int(match[1])
    probe = run("exec", "-T", "app", "python", "-c", PROBE)
    if probe:
        try:
            report["app_dependency_probe"] = json.loads(probe)
        except json.JSONDecodeError:
            report["app_dependency_probe"] = "unavailable"
    # Never print raw container logs or configuration, credentials or responses.
    print("Candidate categorical diagnostics:", json.dumps(report, sort_keys=True), flush=True)
    return report
