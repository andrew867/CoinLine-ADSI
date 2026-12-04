"""Restore an encrypted synthetic candidate to empty volumes and exercise SIP."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import datetime, timezone

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy import recovery
from deploy.init_lab import settings
from live_sip_app import terminal, container_states


SEED = r'''
import asyncio, json, os, sqlite3
from pathlib import Path
from coinline_adsi.store import Store
from coinline_adsi.shadybank import PostgresPinGate, card_key, Rejected
async def main():
    store=Store()
    await store.pool.open(wait=True)
    gate=PostgresPinGate(store,bytes.fromhex(os.environ['ADSI_DATA_KEY']))
    for _ in range(3): await gate.reserve('9000000000000097')
    await store.pool.close()
    path=Path('/var/lib/coinline/providers/feeds.sqlite3')
    db=sqlite3.connect(path)
    db.executescript('CREATE TABLE IF NOT EXISTS budgets(provider TEXT,period TEXT,used INTEGER NOT NULL,PRIMARY KEY(provider,period)); CREATE TABLE IF NOT EXISTS snapshots(key TEXT PRIMARY KEY,value TEXT,fetched REAL,retry REAL NOT NULL);')
    with db:
        db.execute("INSERT INTO budgets VALUES ('synthetic-recovery','fixture-day',17)")
        db.execute("INSERT INTO snapshots VALUES ('synthetic-recovery',?,1,2)",(json.dumps({'title':'SYNTHETIC RECOVERY CACHE'}),))
    db.close()
asyncio.run(main())
'''
VERIFY = r'''
import asyncio, os, sqlite3
from coinline_adsi.store import Store
from coinline_adsi.shadybank import PostgresPinGate, card_key, Rejected
async def main():
    store=Store()
    await store.pool.open(wait=True)
    key=bytes.fromhex(os.environ['ADSI_DATA_KEY'])
    row=await store._one('SELECT attempts,expires_at FROM shadybank_pin_attempts WHERE card_key=%s',(card_key(key,'9000000000000097'),))
    assert row['attempts']==3
    from datetime import datetime,timezone
    assert row['expires_at']>datetime.now(timezone.utc), 'Recovery exceeded the seeded cooldown window.'
    try: await PostgresPinGate(store,key).reserve('9000000000000097')
    except Rejected: pass
    else: raise AssertionError('Cooldown not retained')
    await store.pool.close()
    db=sqlite3.connect('/var/lib/coinline/providers/feeds.sqlite3')
    assert db.execute("SELECT used FROM budgets WHERE provider='synthetic-recovery' AND period='fixture-day'").fetchone()==(17,)
    assert 'SYNTHETIC RECOVERY CACHE' in db.execute("SELECT value FROM snapshots WHERE key='synthetic-recovery'").fetchone()[0]
    db.close()
asyncio.run(main())
'''


def recovery_failure(lab, handset, output, stage):
    """Retain bounded evidence for the actual restored project before cleanup."""
    observed = datetime.now(timezone.utc).isoformat()
    value = {"stage": stage, "observed_at": observed, "project": lab.project,
             "expected_terminal_image": lab.images["ADSI_TERMINAL_IMAGE"],
             "terminal": handset.diagnostics()}
    try:
        selected = subprocess.run([*lab.compose, "ps", "-aq", "app", "gateway", "db"],
                                  cwd=ROOT, env=lab.environment, capture_output=True, timeout=5, check=False)
        ids = selected.stdout.decode().split()
        value["restored_services"] = container_states(ids) if selected.returncode == 0 else {"ps_returncode": selected.returncode}
    except (OSError, subprocess.TimeoutExpired, UnicodeError) as error:
        value["restored_services"] = {"capture_error": type(error).__name__}
    _, stderr = handset.errors.snapshot()
    try:
        recovery.write_private(output / "terminal-stderr.private.log", stderr)
        value["private_stderr_retained"] = True
        value["private_stderr_bytes"] = len(stderr)
        value["private_stderr_sha256"] = hashlib.sha256(stderr).hexdigest()
    except OSError as error:
        value["private_stderr_error_type"] = type(error).__name__
    recovery.write_private(output / "failure-diagnostics.json", (json.dumps(value, indent=2) + "\n").encode())


def recovered_call(lab, output, stage):
    with terminal("6501") as handset:
        try:
            handset.display("RECOVERED ALPHA")
            time.sleep(.8)
            handset.press("0")
            assert handset.process.wait(timeout=20) == 0
        except BaseException:
            try:
                recovery_failure(lab, handset, output, stage)
            except Exception as error:
                print(json.dumps({"recovery_diagnostic_error_type": type(error).__name__}), flush=True)
            raise


def select_restored_project(lab, envfile):
    os.environ.update(settings(envfile))
    os.environ.update(lab.images)
    os.environ.update(COMPOSE_PROJECT_NAME=lab.project, COMPOSE_ENV_FILES=str(envfile.resolve()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--project", required=True, help="Idle disposable source project")
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Fresh ignored recovery work directory")
    parser.add_argument("--web-port", type=int, default=28086)
    parser.add_argument("--sip-port", type=int, default=25066)
    parser.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    args.output.mkdir()
    lab = recovery.Lab(args.project, args.env_file, args.candidate)
    config = settings(args.env_file)
    os.environ.update(config)
    os.environ.update(lab.images)
    os.environ.update(COMPOSE_PROJECT_NAME=args.project, COMPOSE_ENV_FILES=str(args.env_file.resolve()), COMPOSE_FILE=str(ROOT / "compose.yaml"))
    report = {"candidate_sha256": recovery.sha256(args.candidate), "source_commit": lab.commit, "candidate_only": True, "results": {}}
    source_port = config["ADSI_WEB_PORT"]
    env = {**lab.environment, "ADSI_FDM_ENABLE": "1"}
    subprocess.run([*lab.compose, "up", "-d", "--no-deps", "--no-build", "--wait", "app"], cwd=ROOT, env=env, check=True)
    with httpx.Client(base_url=f"http://127.0.0.1:{source_port}/api/v1", headers={"X-Coinline-CSRF": "request"}, timeout=10, trust_env=False) as api:
        api.post("/session", json={"password": config["ADSI_ADMIN_PASSWORD"]}).raise_for_status()
        graph = json.loads((ROOT / "fixtures/apps/weather.graph.json").read_text())
        graph["nodes"][0]["lines"][0] = "RECOVERED ALPHA"
        app = api.post("/apps", json={"name": "Synthetic recovery revision", "graph": graph}).raise_for_status()
        identifier = app.json()["id"]
        api.post(f"/apps/{identifier}/revisions", headers={"If-Match": app.headers["etag"]}, json={"routes": ["infoline"]}).raise_for_status()
        expected = {"app": api.get(f"/apps/{identifier}").json(), "routes": api.get("/routes").json(), "providers": api.get("/providers").json()}
        feature = api.get("/features").raise_for_status()
        api.put("/features", headers={"If-Match": feature.headers["etag"]}, json={"text": "RECOVERY RESIDENT", "version": 9, "approved": True}).raise_for_status()
    # Use the implemented FDM download rather than planting a resident JSON file.
    lab.run("run", "--rm", "-T", "--no-deps", "terminal-emu", "gateway", "fdm")
    assert json.loads(lab.run("run", "--rm", "-T", "--no-deps", "terminal-emu", "resident")) == {"idle_display": "RECOVERY RESIDENT", "version": 9}
    lab.run("exec", "-T", "app", "python", "-c", SEED)
    report["results"]["source_fixture_and_actual_fdm"] = "PASS"
    key, archive = args.output / "recovery.key", args.output / "state.encrypted"
    recovery.write_private(key, recovery.Fernet.generate_key())
    options = argparse.Namespace(**vars(args), key_file=key, archive=archive)
    recovery.backup(options)
    assert not any(path.suffix in (".dump", ".sql", ".tar") for path in args.output.iterdir())
    report["results"]["encrypted_backup"] = "PASS"
    # Stop the source services to release the standard RTP range before restore.
    lab.run("stop", "app", "gateway", "db")
    restored_project = args.project + "-restored"
    restored_env = args.output / ".env.restored"
    options.project, options.env_file = restored_project, restored_env
    recovery_started = time.monotonic()
    recovery.restore(options)
    elapsed = time.monotonic() - recovery_started
    restored = recovery.Lab(restored_project, restored_env, args.candidate)
    with httpx.Client(base_url=f"http://127.0.0.1:{args.web_port}/api/v1", headers={"X-Coinline-CSRF": "request"}, timeout=10, trust_env=False) as api:
        api.post("/session", json={"password": config["ADSI_ADMIN_PASSWORD"]}).raise_for_status()
        assert api.get(f"/apps/{identifier}").json() == expected["app"]
        assert api.get("/routes").json() == expected["routes"]
        assert api.get("/providers").json() == expected["providers"]
    restored.run("exec", "-T", "app", "python", "-c", VERIFY)
    assert json.loads(restored.run("run", "--rm", "-T", "--no-deps", "terminal-emu", "resident")) == {"idle_display": "RECOVERY RESIDENT", "version": 9}
    select_restored_project(restored, restored_env)
    recovered_call(restored, args.output, "first_restored_call")
    report["results"]["restored_objects_and_actual_sip"] = "PASS"
    if args.browser:
        browser_env = {**os.environ, "ADSI_ENV_FILE": str(restored_env.resolve())}
        subprocess.run(["npx.cmd" if os.name == "nt" else "npx", "playwright", "test"], cwd=ROOT / "web", env=browser_env, check=True, timeout=120)
        report["results"]["restored_browser_console"] = "PASS"
    # Deliberately break only the app's ARI credential in this disposable
    # project. The canary must fail, then the exact backed-up settings and
    # image set must restore a usable call without replacing the database.
    db_id = restored.container("db")["Id"]
    wrong = {**restored.environment, "ADSI_ARI_PASSWORD": "synthetic-invalid-recovery-canary"}
    canary = subprocess.run([*restored.compose, "up", "-d", "--no-deps", "--no-build", "--force-recreate", "--wait", "app"],
                            cwd=ROOT, env=wrong, capture_output=True, timeout=90)
    assert canary.returncode != 0, "Invalid recovery canary unexpectedly passed."
    restored.run("up", "-d", "--no-deps", "--no-build", "--force-recreate", "--wait", "app")
    assert restored.container("db")["Id"] == db_id
    restored.run("exec", "-T", "app", "python", "-c", VERIFY)
    recovered_call(restored, args.output, "configuration_canary_recovered_call")
    report["results"]["failed_config_canary_and_recovered_call"] = "PASS"
    broken = args.project + "-recovery-broken-app"
    dockerfile = f'FROM {restored.images["ADSI_APP_IMAGE"]}\nCMD ["python", "-c", "raise SystemExit(42)"]\n'
    subprocess.run(["docker", "build", "-t", broken, "-f", "-", "."], input=dockerfile.encode(), cwd=ROOT,
                   capture_output=True, check=True, timeout=180)
    failure = subprocess.run([*restored.compose, "up", "-d", "--no-deps", "--no-build", "--force-recreate", "--wait", "app"],
                             cwd=ROOT, env={**restored.environment, "ADSI_APP_IMAGE": broken}, capture_output=True, timeout=90)
    assert failure.returncode != 0, "Broken image canary unexpectedly passed."
    restored.run("up", "-d", "--no-deps", "--no-build", "--force-recreate", "--wait", "app")
    assert restored.container("app")["Config"]["Image"] == restored.images["ADSI_APP_IMAGE"]
    assert restored.container("gateway")["Config"]["Image"] == restored.images["ADSI_GATEWAY_IMAGE"]
    assert restored.container("db")["Id"] == db_id
    recovered_call(restored, args.output, "image_canary_recovered_call")
    report["results"]["failed_image_canary_and_digest_rollback"] = "PASS"
    entries = recovery.unseal(archive.read_bytes(), key.read_bytes())
    saved = json.loads(entries["record.json"])
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(saved["created_utc"])).total_seconds()
    assert elapsed < 4 * 3600 and 0 <= age < 24 * 3600
    report.update(recovery_seconds=round(elapsed, 3), backup_age_seconds=round(age, 3), encrypted_sha256=recovery.sha256(archive))
    with (args.output / "report.json").open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    restored.run("stop", "app", "gateway", "db")
    lab.run("start", "--wait", "db", "gateway", "app")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
