"""Read the immutable alpha package contract without a host-side dependency install."""

import hashlib
import json
from pathlib import Path
import re


PROFILES = {
    "standard": ("standard", "gateway", (), "ADSI_APP_IMAGE", "ADSI_GATEWAY_IMAGE", "ADSI_TERMINAL_IMAGE"),
    "native": ("native_mail", "gateway_native", ("compose.native.yaml",), "ADSI_APP_IMAGE", "ADSI_NATIVE_GATEWAY_IMAGE", "ADSI_TERMINAL_IMAGE"),
    "emu": ("co_loopback", "gateway_emu", ("compose.emu.yaml",), "ADSI_EMU_APP_IMAGE", "ADSI_EMU_GATEWAY_IMAGE", "ADSI_EMU_TERMINAL_IMAGE"),
    "co-lan": ("co_lan", "gateway_co_lan", ("compose.co-lan.yaml",), "ADSI_CO_LAN_APP_IMAGE", "ADSI_CO_LAN_GATEWAY_IMAGE", "ADSI_CO_LAN_TERMINAL_IMAGE"),
}
MANDATORY_CASES = {f"AT{n:02}" for n in (*range(1, 21), 29)}
COORDINATED_CASES = {f"AT{n:02}" for n in range(24, 28)}
COMPOSE_FILES = {"compose.yaml", "compose.native.yaml", "compose.emu.yaml", "compose.co-lan.yaml", "deploy/postgres/00-roles.sh"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def version(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:[-+][A-Za-z0-9.-]+)?", value) if isinstance(value, str) else None
    require(match is not None, "Invalid version.")
    return tuple(int(part or 0) for part in match.groups())


def reference(image: dict, platform: str) -> str:
    repository, digest = image.get("repository"), image.get("digest")
    require(isinstance(repository, str) and re.fullmatch(r"[a-z0-9][a-z0-9./:_-]+", repository) is not None,
            "Invalid image repository.")
    require(isinstance(digest, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", digest) is not None,
            "Image lacks an immutable digest.")
    os_name, architecture = platform.split("/", 1)
    matches = [item for item in image.get("platforms", []) if item.get("os") == os_name and item.get("architecture") == architecture]
    require(len(matches) == 1 and re.fullmatch(r"sha256:[0-9a-f]{64}", str(matches[0].get("digest", ""))) is not None,
            f"Image is not qualified for {platform}.")
    return f"{repository}@{digest}"


def compose_hashes(root: Path, files: dict, overlays: tuple[str, ...]) -> None:
    require(set(files) <= COMPOSE_FILES and set(files) >= {"compose.yaml", "deploy/postgres/00-roles.sh", *overlays}, "Release Compose file inventory is incomplete.")
    for relative, digest in files.items():
        require(isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) is not None and
                sha256(root / relative) == digest, f"Release file hash differs: {relative}")


def component_images(components: dict, profile: str, platform: str) -> dict[str, str]:
    _, gateway, _, app_var, gateway_var, terminal_var = PROFILES[profile]
    images = {app_var: reference(components["app"], platform), gateway_var: reference(components[gateway], platform),
              terminal_var: reference(components["terminal"], platform), "ADSI_POSTGRES_IMAGE": reference(components["postgres"], platform)}
    if "reference" in components:
        images["ADSI_REFERENCE_IMAGE"] = reference(components["reference"], platform)
    return images


def candidate_images(path: Path, root: Path, profile: str, platform: str) -> tuple[dict[str, str], str]:
    """An explicitly unqualified digest set for isolated candidate tests only."""
    document = json.loads(path.read_text(encoding="utf-8"))
    try:
        require(document["candidate_version"] == 1 and document["candidate_only"] is True and
                "release_tag" not in document and "verification" not in document, "Not a candidate-only digest record.")
        commit = document["source_commit"]
        require(re.fullmatch(r"[0-9a-f]{40}", commit) is not None, "Invalid candidate commit.")
        require(profile in document["profiles"], "Candidate does not include the selected profile.")
        compose_hashes(root, document["compose"]["files"], PROFILES[profile][2])
        return component_images(document["components"], profile, platform), commit
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Incomplete candidate manifest.") from error


def install_images(path: Path, root: Path, profile: str, platform: str) -> tuple[dict[str, str], str]:
    """Validate the install-relevant subset of an already qualified release manifest.

    Publication validates the full JSON Schema, artifact evidence and CI identity.
    Installation independently rejects incomplete gates, mutable image references,
    unsupported profiles/platforms and mismatched Compose input bytes.
    """
    document = json.loads(path.read_text(encoding="utf-8"))
    try:
        tag = document["release_tag"]
        require(document["manifest_version"] == 1 and isinstance(tag, str) and
                re.fullmatch(r"v\d+\.\d+\.\d+-alpha\.\d+", tag) is not None, "Unsupported alpha manifest version or tag.")
        require(re.fullmatch(r"[0-9a-f]{40}", document["source_commit"]) is not None, "Invalid source commit.")
        kind = document["release_class"]
        require(kind in ("standalone", "coordinated"), "Unknown release class.")
        evidence = document["verification"]
        require(evidence["required_gates_passed"] is True, "Release gates are not approved.")
        cases = evidence["cases"]
        require(set(cases) == {f"AT{n:02}" for n in range(1, 30)} and
                all(value in ("PASS", "NOT APPLICABLE") for value in cases.values()), "Incomplete release test record.")
        needed = set(MANDATORY_CASES)
        profiles = document["profiles"]
        if kind == "coordinated":
            needed |= COORDINATED_CASES
            require(set(document["companions"]) >= {"coinline", "coinline_emu"}, "Coordinated release lacks companion identities.")
            require(all(profiles[name]["status"] == "supported" for name in ("co_loopback", "co_lan")), "Coordinated profiles are not supported.")
        else:
            require(all(profiles[name]["status"] != "supported" for name in ("co_loopback", "co_lan")), "Standalone release cannot claim CO qualification.")
        for name, case in (("fdm", "AT21"), ("native_mail", "AT22"), ("shadybank_demo", "AT23")):
            if profiles[name]["status"] == "supported":
                needed.add(case)
        if profiles["shadybank_demo"]["status"] == "supported":
            require("shadybank" in document["companions"], "ShadyBank contract identity is missing.")
        require(all(cases[case] == "PASS" for case in needed), "A mandatory release test has not passed.")
        name, _, overlays, _, _, _ = PROFILES[profile]
        require(profiles[name]["status"] == "supported", "The selected profile is not supported by this release.")
        compose_hashes(root, document["compose"]["files"], overlays)
        components = document["components"]
        if kind == "coordinated":
            require(set(components) >= {"gateway_emu", "gateway_co_lan"}, "Coordinated gateway images are missing.")
        if profiles["native_mail"]["status"] == "supported":
            require("gateway_native" in components, "Native gateway image is missing.")
        return component_images(components, profile, platform), tag
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError("Incomplete alpha manifest.") from error
