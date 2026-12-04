"""Create local lab configuration without printing credentials."""

import argparse
import os
from pathlib import Path
import re
import secrets


ROOT = Path(__file__).resolve().parents[1]


def settings(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        name = name.strip().removeprefix("export ").strip()
        if sep and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name):
            values[name] = value
    return values


def initialize(path: Path, defaults: dict[str, str] | None = None) -> bool:
    """Add only missing settings; do not rotate credentials on restart."""
    values = {
        **{f"ADSI_{name}": secrets.token_hex(32) for name in
           ("SIP_PASSWORD", "ARI_PASSWORD", "ADMIN_PASSWORD", "DATABASE_PASSWORD", "DATABASE_ADMIN_PASSWORD", "DATA_KEY")},
        "ADSI_DEMO_PIN": f"{secrets.randbelow(10**8):08d}",
        "ADSI_NATIVE_MAIL_PIN": f"{secrets.randbelow(10**8):08d}",
    }
    if values.keys() & (defaults or {}).keys():
        raise ValueError("Generated credential defaults cannot be overridden.")
    values.update(defaults or {})
    for name, value in values.items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) or "\n" in value or "\r" in value:
            raise ValueError("Invalid generated configuration setting.")
    try:
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        existing = path.read_text(encoding="utf-8")
        known = settings(path)
        missing = values.keys() - known.keys()
        if missing:
            with path.open("a", encoding="utf-8") as target:
                if existing and not existing.endswith("\n"):
                    target.write("\n")
                for name in sorted(missing):
                    target.write(f"{name}={values[name]}\n")
        return False
    else:
        with os.fdopen(descriptor, "w", encoding="utf-8") as target:
            for name, value in values.items():
                target.write(f"{name}={value}\n")
        return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    args = parser.parse_args()
    print("Created local lab configuration." if initialize(args.env_file) else "Existing lab settings preserved.")


if __name__ == "__main__":
    main()
