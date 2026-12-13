"""Yerel Git commit'inden kurulum ZIP'i üretir."""

import argparse
import hashlib
import os
import re
import subprocess
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

ROOT_FILES = {".gitignore", "VERSION", "README.md", "CHANGELOG.md", "LICENSE"}


PROFILES = {
    "full": ("SmartLibrary", None),
    "pi": ("SmartLibrary-Pi", ("gate_controller/", "scripts/pi/")),
    "windows": ("SmartLibrary-Windows", ("backend/", "frontend/", "scripts/windows/", "scripts/deployment/")),
}


def in_profile(name: str, profile: str) -> bool:
    prefixes = PROFILES[profile][1]
    return prefixes is None or "/" not in name or name.startswith(prefixes) or name.startswith("docs/")


def deployable(name: str) -> bool:
    path = PurePosixPath(name)
    if name == "scripts/deployment/package_release.py":
        return False
    if name in ROOT_FILES or name in {"backend/.env.example", "gate_controller/.env.example"}:
        return True
    if any(part.startswith(".") or part in {"tests", "node_modules", "logs", "__pycache__", "test-results"}
           for part in path.parts):
        return False
    if name.startswith("docs/"):
        return path.suffix == ".md"
    if name.startswith("frontend/"):
        return path.suffix in {".html", ".js", ".css", ".svg", ".png", ".webp", ".ico", ".md"}
    if name.startswith(("backend/", "gate_controller/")):
        return (path.suffix in {".py", ".md"} or path.name in {"requirements.txt", "requirements-hardware.txt", "requirements-pi-apt.txt"}
                or path.suffix == ".service")
    if name.startswith(("scripts/windows/", "scripts/pi/", "scripts/deployment/")):
        return path.suffix in {".ps1", ".py", ".sh", ".service", ".md"} and not path.stem.startswith("test_")
    return False


def _git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def create_package(repo: Path, ref: str, destination: Path, profile: str = "full") -> tuple[str, str]:
    commit = _git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}").decode().strip()
    version = _git(repo, "show", f"{commit}:VERSION").decode().strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Invalid release VERSION")
    entries = _git(repo, "ls-tree", "-r", "-z", commit).decode().split("\0")
    files = []
    for entry in filter(None, entries):
        metadata, name = entry.split("\t", 1)
        if metadata.split()[0] in {"100644", "100755"} and deployable(name) and in_profile(name, profile):
            files.append(name)
    required = {"full": {"backend/app/main.py", "frontend/index.html", "gate_controller/main.py"},
                "pi": {"gate_controller/main.py", "scripts/pi/install.py"},
                "windows": {"backend/app/main.py", "frontend/index.html", "scripts/windows/staff.ps1"}}[profile]
    if not required <= set(files):
        raise ValueError("Commit lacks the deployable application files")
    destination = destination.absolute()
    with TemporaryDirectory(dir=destination.parent) as tmp:
        zip_path = Path(tmp) / "release.zip"
        subprocess.run(["git", "-C", str(repo), "archive", "--format=zip",
                        f"--prefix={PROFILES[profile][0]}-v{version}/", f"--output={zip_path}", commit,
                        "--", *files], check=True)
        with zip_path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        os.link(zip_path, destination)
    return commit, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--ref", default="HEAD")
    parser.add_argument("--profile", choices=sorted(PROFILES), default="full")
    args = parser.parse_args()
    try:
        commit, digest = create_package(Path(__file__).resolve().parents[2], args.ref, args.destination, args.profile)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Package creation failed: {exc}\n")
    print(f"Commit: {commit}\nSHA256: {digest}\nArchive: {args.destination}")


if __name__ == "__main__":
    main()
