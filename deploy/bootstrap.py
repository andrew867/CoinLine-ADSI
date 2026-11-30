"""Start a local source or qualified digest-pinned alpha without a manual setup step."""

import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from .alpha_manifest import PROFILES, candidate_images, install_images, version
    from .init_lab import ROOT, initialize, settings
else:
    from alpha_manifest import PROFILES, candidate_images, install_images, version
    from init_lab import ROOT, initialize, settings


PROJECTS = {"standard": "coinline-adsi", "native": "coinline-adsi-native",
            "emu": "coinline-adsi-emu", "co-lan": "coinline-adsi-co-lan"}
PORTS = {"standard": ("ADSI_WEB_PORT", "8080"), "native": ("ADSI_WEB_PORT", "8080"),
         "emu": ("ADSI_EMU_WEB_PORT", "8089"), "co-lan": ("ADSI_CO_LAN_WEB_PORT", "8090")}
VOLUMES = {"standard": "ADSI_DB_VOLUME", "native": "ADSI_DB_VOLUME",
           "emu": "ADSI_EMU_DB_VOLUME", "co-lan": "ADSI_CO_LAN_DB_VOLUME"}
PRIVATE_NETWORKS = [ipaddress.ip_network(net) for net in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def private_address(value: str) -> bool:
    try:
        address = ipaddress.IPv4Address(value)
    except ValueError:
        return False
    return any(address in network for network in PRIVATE_NETWORKS)


def valid_port(value: str) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9]{1,5}", value) is not None and 1 <= int(value) <= 65535


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("action", choices=("up", "view", "config"), nargs="?", default="up")
    result.add_argument("--profile", choices=tuple(PROFILES), default="standard")
    result.add_argument("--project", help="Unique Compose project name; defaults to the selected profile")
    result.add_argument("--env-file", type=Path, help="Ignored environment file for this project")
    artifact = result.add_mutually_exclusive_group()
    artifact.add_argument("--manifest", type=Path, help="Install an approved alpha by digest instead of building source")
    artifact.add_argument("--candidate", type=Path, help="Test an unqualified digest set in an isolated synthetic lab")
    result.add_argument("--web-port", help="Initial loopback console port")
    result.add_argument("--sip-port", help="Initial SIP port for the authenticated standard/native profile")
    result.add_argument("--bind", help="Initial private IPv4 SIP bind address; loopback is the standard default")
    result.add_argument("--peer", help="Exact authorized private CO address for the co-lan profile")
    result.add_argument("--terminal-port", type=int, default=8091)
    return result


def configure(root: Path, args):
    project = args.project or PROJECTS[args.profile]
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", project):
        raise ValueError("Invalid Compose project name.")
    default_name = ".env" if project == PROJECTS["standard"] else f".env.{project}"
    path = (args.env_file or root / default_name).resolve()
    current = settings(path)
    marker = {"ADSI_BOOTSTRAP_PROJECT": project, "ADSI_BOOTSTRAP_PROFILE": args.profile}
    for name, value in marker.items():
        if name in current and current[name] != value:
            raise ValueError("Environment file belongs to a different lab; select its project or a new file.")

    web_var, web_default = PORTS[args.profile]
    defaults = {**marker, VOLUMES[args.profile]: f"{project}_db"}

    def select(name, supplied, default):
        if supplied is not None and name in current and current[name] != supplied:
            raise ValueError(f"Existing {name} differs; choose a new environment file or edit the intended setting.")
        value = current.get(name, supplied if supplied is not None else default)
        if value is not None:
            defaults[name] = value
        return value

    web_port = select(web_var, args.web_port, web_default)
    if not valid_port(web_port):
        raise ValueError("Invalid web port.")
    if args.profile in ("standard", "native"):
        if args.peer:
            raise ValueError("--peer is only used with co-lan.")
        sip_port = select("ADSI_SIP_PORT", args.sip_port, "5060")
        bind = select("ADSI_BIND", args.bind, "127.0.0.1")
        if not valid_port(sip_port) or (bind != "127.0.0.1" and not private_address(bind)):
            raise ValueError("Use a valid SIP port and loopback or private IPv4 bind address.")
    elif args.profile == "emu":
        if args.bind or args.peer or args.sip_port:
            raise ValueError("The emulator overlay uses fixed loopback SIP 5069.")
    else:
        if args.sip_port:
            raise ValueError("The CO LAN overlay uses SIP 5070.")
        host = select("ADSI_CO_LAN_BIND", args.bind, None)
        peer = select("ADSI_CO_LAN_PEER", args.peer, None)
        if not host or not peer or not private_address(host) or not private_address(peer) or host == peer:
            raise ValueError("The CO LAN overlay requires distinct private IPv4 --bind and --peer addresses.")

    _, _, overlays, app_var, gateway_var, terminal_var = PROFILES[args.profile]
    defaults.update({app_var: f"{project}-app", gateway_var: f"{project}-gateway",
                     terminal_var: f"{project}-terminal", "ADSI_REFERENCE_IMAGE": f"{project}-reference",
                     "ADSI_POSTGRES_IMAGE": f"{project}-postgres"})
    created = initialize(path, defaults)
    return project, path, web_port, overlays, created


def isolated_environment():
    # The selected environment file is the configuration authority. Do not
    # inherit unrelated lab credentials, image overrides or Compose selectors.
    return {key: value for key, value in os.environ.items() if not key.startswith(("ADSI_", "COMPOSE_"))}


def run(args, root=ROOT):
    if not 1 <= args.terminal_port <= 65535:
        raise ValueError("Invalid handset web port.")
    project, env_file, web_port, overlays, created = configure(root, args)
    print("Created local lab settings." if created else "Existing lab settings preserved.", flush=True)
    environment = isolated_environment()
    files = (root / "compose.yaml", *(root / overlay for overlay in overlays))
    compose = ["docker", "compose", "--project-name", project, "--env-file", str(env_file)]
    for path in files:
        compose.extend(("-f", str(path)))
    compose.extend(("--profile", "verify"))

    def command(argv, *, capture=False):
        return subprocess.run(argv, cwd=root, env=environment, check=True, text=True, capture_output=capture)

    minimum = (2, 24, 4)
    artifact = args.manifest or args.candidate
    if artifact:
        manifest = json.loads(artifact.read_text(encoding="utf-8"))
        minimum = max(minimum, version(manifest["compose"]["compose_minimum"]))
        if sys.version_info[:3] < version(manifest["compose"]["python_minimum"]):
            raise ValueError("Python is older than the release requires.")
        platform = command(["docker", "version", "--format", "{{.Server.Os}}/{{.Server.Arch}}"], capture=True).stdout.strip()
        if args.candidate:
            config = settings(env_file)
            if any(config.get(key) == "1" for key in ("ADSI_PRIVATE_BALANCES", "ADSI_LOCAL_PRIVATE_CALLS", "ADSI_LOCAL_BANK_ENROLLMENT")) or config.get("ADSI_SHADYBANK_MODE") == "live":
                raise ValueError("Candidate tests require an isolated synthetic lab.")
            images, commit = candidate_images(artifact, root, args.profile, platform)
            print(f"Using UNQUALIFIED candidate {commit[:12]} ({platform}); test lab only.", flush=True)
        else:
            images, tag = install_images(artifact, root, args.profile, platform)
            print(f"Using qualified release {tag} ({platform}).", flush=True)
        environment.update(images)
    else:
        images = None

    compose_version = command(["docker", "compose", "version", "--short"], capture=True).stdout.strip()
    if version(compose_version) < minimum:
        raise ValueError("Docker Compose is older than this installer requires.")
    command([*compose, "config", "-q"])
    if args.action == "config":
        print("Compose configuration valid.")
        return
    if args.action == "view":
        view = [sys.executable, str(root / "terminal-emu/view.py"), "--port", str(args.terminal_port),
                "--project", project, "--env-file", str(env_file)]
        for path in files:
            view.extend(("--compose-file", str(path)))
        if os.name == "posix":
            # Keep the foreground PID responsible for the listening socket.
            os.chdir(root)
            os.execvpe(view[0], view, environment)
        command(view)
        return
    if images is None:
        print("Building the source images; the first Asterisk and handset build takes a long time.", flush=True)
        command([*compose, "build", "db", "gateway", "app", "terminal-emu", "reference"])
    else:
        for image in dict.fromkeys(images.values()):
            command(["docker", "pull", image])
    command([*compose, "up", "-d", "--no-build", "--wait", "gateway", "app"])
    print(f"Lab ready: http://127.0.0.1:{web_port}", flush=True)
    print(f"Read only ADSI_ADMIN_PASSWORD from {env_file.name}; use the same options with the view action.", flush=True)


def main():
    args = parser().parse_args()
    try:
        run(args)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        # Do not render command environments or manifest contents on failure.
        if isinstance(error, ValueError):
            print(f"Bootstrap failed: {error}", file=sys.stderr)
        else:
            print(f"Bootstrap failed ({type(error).__name__}); check Docker and the selected configuration.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
