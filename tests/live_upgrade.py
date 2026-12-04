"""Record a legacy synthetic lab state, then verify the in-place candidate migration."""

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from deploy.init_lab import settings
from live_sip_app import terminal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=("prepare", "verify"))
    parser.add_argument("--project", required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    parser.add_argument("--record", type=Path, required=True)
    args = parser.parse_args()
    envfile = args.env_file.resolve()
    config = settings(envfile)
    assert config["ADSI_BOOTSTRAP_PROJECT"] == args.project and config["ADSI_BOOTSTRAP_PROFILE"] == "standard"
    assert all(config.get(key, "0") != "1" for key in ("ADSI_LOCAL_BANK_ENROLLMENT", "ADSI_LOCAL_PRIVATE_CALLS", "ADSI_PRIVATE_BALANCES"))
    assert config.get("ADSI_SHADYBANK_MODE") != "live"
    compose = ["docker", "compose", "--project-name", args.project, "--env-file", str(envfile), "-f", "compose.yaml", "--profile", "verify"]
    child_env = {key: value for key, value in os.environ.items() if not key.startswith(("ADSI_", "COMPOSE_"))}

    def run(*arguments, capture=False):
        return subprocess.run([*compose, *arguments], cwd=ROOT, env=child_env, check=True, text=True, capture_output=capture, timeout=120)

    def sql(query):
        return run("exec", "-T", "db", "psql", "-U", "coinline", "-d", "coinline", "-At", "-v", "ON_ERROR_STOP=1", "-c", query, capture=True).stdout.strip()

    @contextmanager
    def client():
        with httpx.Client(base_url=f"http://127.0.0.1:{config['ADSI_WEB_PORT']}", timeout=10, trust_env=False,
                          headers={"X-Coinline-CSRF": "request"}) as connection:
            connection.post("/api/v1/session", json={"password": config["ADSI_ADMIN_PASSWORD"]}).raise_for_status()
            yield connection

    if args.phase == "prepare":
        assert not args.record.exists()
        assert sql("SELECT to_regclass('public.schema_migrations')") == "", "The prepared fixture must predate the migration ledger."
        graph = json.loads((ROOT / "fixtures/apps/weather.graph.json").read_text())
        graph["nodes"][0]["lines"][0] = "UPGRADE FIXTURE"
        with client() as api:
            response = api.post("/api/v1/apps", json={"name": "Synthetic alpha upgrade fixture", "graph": graph}).raise_for_status()
            identifier = response.json()["id"]
            api.post(f"/api/v1/apps/{identifier}/revisions", headers={"If-Match": response.headers["etag"]},
                     json={"routes": ["infoline"]}).raise_for_status()
            record = {"project": args.project, "env_hash": hashlib.sha256(envfile.read_bytes()).hexdigest(),
                      "db": run("ps", "-q", "db", capture=True).stdout.strip(), "app": identifier,
                      "detail": api.get(f"/api/v1/apps/{identifier}").raise_for_status().json(),
                      "routes": api.get("/api/v1/routes").raise_for_status().json(),
                      "providers": api.get("/api/v1/providers").raise_for_status().json()}
        with args.record.open("x", encoding="utf-8") as output:
            json.dump(record, output, indent=2)
        print("Prepared a custom published application on the pre-ledger database.")
        return

    record = json.loads(args.record.read_text())
    assert record["project"] == args.project and record["env_hash"] == hashlib.sha256(envfile.read_bytes()).hexdigest()
    subprocess.run([sys.executable, str(ROOT / "deploy/bootstrap.py"), "up", "--project", args.project,
                    "--env-file", str(envfile)], cwd=ROOT, env=child_env, check=True)
    assert record["db"] == run("ps", "-q", "db", capture=True).stdout.strip()
    expected = [f"{path.name}|{hashlib.sha256(path.read_bytes()).hexdigest()}" for path in sorted((ROOT / "service/coinline_adsi/migrations").glob("*.sql"))]

    def verify():
        assert sql("SELECT name,sha256 FROM schema_migrations ORDER BY name").splitlines() == expected
        with client() as api:
            assert api.get("/health").json() == {"ready": True}
            assert api.get(f"/api/v1/apps/{record['app']}").raise_for_status().json() == record["detail"]
            assert api.get("/api/v1/routes").raise_for_status().json() == record["routes"]
            assert api.get("/api/v1/providers").raise_for_status().json() == record["providers"]

    verify()
    run("run", "--rm", "-T", "--no-deps", "migrate")
    verify()
    # Deliberately inject one future-version marker in this disposable fixture.
    # It must not be accepted by the old candidate or alter the published route.
    marker = "999-alpha-fixture.sql"
    assert sql(f"SELECT count(*) FROM schema_migrations WHERE name='{marker}'") == "0"
    try:
        sql(f"INSERT INTO schema_migrations(name,sha256) VALUES ('{marker}', '{'f' * 64}')")
        try:
            run("run", "--rm", "-T", "--no-deps", "migrate", capture=True)
        except subprocess.CalledProcessError as error:
            assert "Database migration history is incompatible" in (error.stdout + error.stderr)
        else:
            raise AssertionError("An incompatible migration history was accepted.")
        with client() as api:
            health = api.get("/health")
            assert health.status_code == 503 and health.json() == {"ready": False}
            assert api.get("/live").json() == {"alive": True}
            assert api.get("/api/v1/routes").raise_for_status().json() == record["routes"]
    finally:
        sql(f"DELETE FROM schema_migrations WHERE name='{marker}' AND sha256='{'f' * 64}'")
    verify()
    # The existing SIP test controller uses the selected named Compose network.
    os.environ.update(config)
    os.environ.update(COMPOSE_PROJECT_NAME=args.project, COMPOSE_ENV_FILES=str(envfile), COMPOSE_FILE=str(ROOT / "compose.yaml"))
    with terminal("6501") as handset:
        handset.display("UPGRADE FIXTURE")
        time.sleep(.8)
        handset.press("0")
        assert handset.process.wait(timeout=20) == 0
    print("Verified legacy upgrade, exact migration ledger, repeated migration, incompatible history rejection, preserved custom revision/settings and actual SIP call.")


if __name__ == "__main__":
    main()
