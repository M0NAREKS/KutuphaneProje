#!/usr/bin/env python3
"""Install or upgrade the independently deployed Raspberry Pi gate."""

import argparse
import grp
import hashlib
import json
import os
import platform
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

APP = "smartlibrary-gate"
UNIT = f"{APP}.service"
SCRIPT_DIR = Path(__file__).resolve().parent
SOURCE = SCRIPT_DIR.parent.parent / "gate_controller"
MIN_PYTHON = (3, 11)
ARM_MACHINES = {"aarch64", "arm64", "armv7l", "armv6l"}
DEBIAN_FAMILY = {"debian", "raspbian"}
GPIO_PACKAGES = ("python3-gpiozero", "python3-lgpio")
APT_MANIFEST = "requirements-pi-apt.txt"


def run(*command: str) -> None:
    subprocess.run(command, check=True)


def read_os_release(path: Path = Path("/etc/os-release")) -> dict[str, str]:
    values = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return values
    for line in lines:
        key, separator, value = line.partition("=")
        if separator and re.fullmatch(r"[A-Z_]+", key):
            values[key] = value.strip().strip("\"'")
    return values


def package_state(package: str) -> tuple[bool | None, bool | None]:
    """(kurulu, depoda var) döner; apt/dpkg yoksa None."""
    try:
        status = subprocess.run(["dpkg-query", "-W", "-f=${Status}", package], capture_output=True,
                                text=True, check=False).stdout
        policy = subprocess.run(["apt-cache", "policy", package], capture_output=True, text=True,
                                check=False, env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"}).stdout
    except OSError:
        return None, None
    candidate = re.search(r"^\s*Candidate:\s*(\S+)", policy, re.MULTILINE)
    return "install ok installed" in status, bool(candidate and candidate.group(1) != "(none)")


def system_report(args: argparse.Namespace, live: bool, os_release: dict[str, str] | None = None) -> tuple[list[str], list[str], list[str]]:
    """Ayrıştırılmış (bilgi, uyarı, engel) listelerini döner. Hiçbir şeyi değiştirmez."""
    info, warnings, blockers = [], [], []
    os_release = read_os_release() if os_release is None else os_release
    machine = platform.machine().lower()
    arm = machine in ARM_MACHINES
    version = ".".join(map(str, sys.version_info[:3]))
    name = os_release.get("PRETTY_NAME", "unknown")
    info.append(f"OS: {name}; codename={os_release.get('VERSION_CODENAME', '?')}; "
                f"architecture={machine}; python={version}")
    if sys.version_info[:2] < MIN_PYTHON:
        blockers.append(f"Python {'.'.join(map(str, MIN_PYTHON))}+ is required (found {version})")
    family = {os_release.get("ID", "")} | set(os_release.get("ID_LIKE", "").split())
    if not family & DEBIAN_FAMILY:
        warnings.append("Not a Debian-family system; package checks are skipped")
    if not arm:
        warnings.append("Not an ARM machine: this is an x86 simulation, not hardware validation")
        if args.hardware and live:
            blockers.append("--hardware on a live system requires a Raspberry Pi ARM machine")
    if not live:
        return info, warnings, blockers
    if importlib_util_find("ensurepip") is None:
        blockers.append("python3-venv is missing (sudo apt install python3-venv)")
    needed = []
    if args.reader_device or args.gpio_device or args.hardware:
        needed.append("acl")
    if args.hardware:
        needed.extend(GPIO_PACKAGES)
    missing = []
    for package in needed:
        installed, available = package_state(package)
        if installed is None or installed:
            continue
        if available:
            missing.append(package)
        elif package == "acl":
            blockers.append("Package acl is missing and has no apt candidate")
        else:
            warnings.append(f"{package} has no apt candidate; pip packages will be used instead")
    if missing:
        command = "sudo apt install " + " ".join(missing)
        (warnings if getattr(args, "install_system_packages", False) else blockers).append(
            f"Missing system packages: {', '.join(missing)} ({command} or --install-system-packages)")
    return info, warnings, blockers


def importlib_util_find(name: str):
    import importlib.util

    try:
        return importlib.util.find_spec(name)
    except (ImportError, ValueError):
        return None


def install_system_packages(args: argparse.Namespace) -> None:
    """Eksik apt paketlerini kurar. PEP 668 nedeniyle sistem pip'ine dokunulmaz."""
    needed = ["python3-venv"] if importlib_util_find("ensurepip") is None else []
    if args.reader_device or args.gpio_device or args.hardware:
        needed.append("acl")
    if args.hardware:
        needed.extend(GPIO_PACKAGES)
    missing = [package for package in needed if package_state(package) == (False, True)]
    if missing:
        print("Installing system packages: " + " ".join(missing))
        subprocess.run(["apt-get", "install", "-y", "--no-install-recommends", *missing], check=True,
                       env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "DEBIAN_FRONTEND": "noninteractive"})


def publish(path: Path, content: bytes, mode: int, *, keep_existing: bool = False, owner=None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(content)
            os.fchmod(output.fileno(), mode)
            if owner is not None:
                os.fchown(output.fileno(), *owner)
        if keep_existing:
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
        else:
            os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def runtime_files() -> list[Path]:
    return sorted(
        path for path in SOURCE.rglob("*")
        if path.is_file() and not path.is_symlink()
        and (path.suffix == ".py" and not {"tests", "__pycache__", "logs"}.intersection(path.parts)
             or path.name in {"requirements.txt", "requirements-hardware.txt", APT_MANIFEST})
    )


def install_release(base: Path, *, hardware: bool) -> Path:
    files = runtime_files()
    digest = hashlib.sha256(f"{sys.version_info[:3]} hardware={hardware}".encode())
    for path in files:
        digest.update(path.relative_to(SOURCE).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    releases = base / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    release = releases / digest.hexdigest()[:20]
    if release.is_symlink():
        raise ValueError("Release directory must not be a symlink")
    if not (release / ".ready").is_file():
        # Sanal ortam son yolunda kurulur. Başarısız aday etkin bağlantıyı değiştirmez.
        if release.exists():
            if (base / "current").resolve() == release:
                raise ValueError("Refusing to replace an incomplete active release")
            shutil.rmtree(release)
        release.mkdir(mode=0o755)
        try:
            for path in files:
                destination = release / "gate_controller" / path.relative_to(SOURCE)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, destination)
            venv = [sys.executable, "-m", "venv"]
            if hardware:
                venv.append("--system-site-packages")
            run(*venv, str(release / "venv"))
            pip = str(release / "venv/bin/python")
            manifest = "requirements.txt"
            if hardware:
                # apt'in GPIO Zero ve lgpio paketleri sistem sitesinden görünüyorsa pip ile yeniden kurulmaz.
                try:
                    apt_ready = subprocess.run([pip, "-c", "import gpiozero, lgpio"], capture_output=True,
                                               check=False).returncode == 0
                except OSError:
                    apt_ready = False
                manifest = APT_MANIFEST if apt_ready else "requirements-hardware.txt"
            run(pip, "-m", "pip", "--disable-pip-version-check", "install", "-r",
                str(release / "gate_controller" / manifest))
            run(pip, "-m", "pip", "check")
            if hardware:
                (release / ".hardware").touch()
            (release / ".ready").touch()
        except BaseException:
            shutil.rmtree(release)
            raise
    return release


def get_service_account() -> tuple[int, int]:
    try:
        user = pwd.getpwnam(APP)
    except KeyError:
        run("useradd", "--system", "--user-group", "--home-dir", f"/var/lib/{APP}",
            "--shell", "/usr/sbin/nologin", APP)
        user = pwd.getpwnam(APP)
    group = grp.getgrnam(APP)
    if user.pw_uid == 0 or user.pw_gid != group.gr_gid or group.gr_gid == 0:
        raise ValueError("Refusing existing service account with unexpected UID or group")
    return user.pw_uid, group.gr_gid


def check_device(value: str, pattern: str, live: bool) -> None:
    if not re.fullmatch(pattern, value):
        raise ValueError("Expected one explicit RFID or gpiochip character device path")
    if live and not stat.S_ISCHR(Path(value).stat().st_mode):
        raise ValueError("Configured path is not a character device")


def policy_configuration(release: Path, config: Path) -> dict[str, str]:
    command = (
        "import json, sys; from pathlib import Path; from gate_controller.config import read_environment; "
        "settings = read_environment(Path(sys.argv[1])); print(json.dumps({key: settings.get(key, '') "
        "for key in ('READER_MODE', 'OUTPUT_MODE', 'RFID_TRANSPORT', 'RFID_USB_DEVICE', 'RFID_USB_VID_PID')}))"
    )
    result = subprocess.run([str(release / "venv/bin/python"), "-c", command, str(config)],
                            cwd=release, env={"PATH": "/usr/bin:/bin"}, check=True, capture_output=True)
    return json.loads(result.stdout)


def device_overrides(root: Path, args: argparse.Namespace, live: bool, release: Path, config: Path, hardware: bool) -> None:
    drop_in = root / f"etc/systemd/system/{UNIT}.d/60-hardware.conf"
    if not (args.reader_device or args.gpio_device or drop_in.is_file()):
        return
    if not hardware:
        raise ValueError("Device access requires --hardware")
    settings = policy_configuration(release, config)
    previous = drop_in.read_text() if drop_in.is_file() else ""
    old_nodes = dict(re.findall(r"^Environment=SMARTLIBRARY_(READER|GPIO)_DEVICE=(\S+)$", previous, re.MULTILINE))
    reader_node = args.reader_device
    gpio_node = args.gpio_device
    if reader_node is None and settings["READER_MODE"].strip().upper() == "REAL":
        reader_node = old_nodes.get("READER")
    if gpio_node is None and settings["OUTPUT_MODE"].strip().upper() == "GPIO":
        gpio_node = old_nodes.get("GPIO")
    lines = ["[Service]"]
    devices = []
    rules = ['# Smart Library exact device ACLs.']
    if reader_node:
        node = reader_node
        check_device(node, r"/dev/(?:hidraw|ttyUSB|ttyACM)[0-9]+", live and args.reader_device is not None)
        access = "r" if node.startswith("/dev/hidraw") else "rw"
        subsystem, transport = ("hidraw", "hid") if access == "r" else ("tty", "serial")
        topology = settings["RFID_USB_DEVICE"].strip()
        identity = settings["RFID_USB_VID_PID"].strip().lower()
        if (settings["READER_MODE"].strip().upper() != "REAL" or settings["RFID_TRANSPORT"].strip().lower() != transport
                or not re.fullmatch(r"[0-9]+-[0-9]+(?:\.[0-9]+)*", topology)
                or not re.fullmatch(r"[a-f0-9]{4}:[a-f0-9]{4}", identity)):
            raise ValueError("Reader grant must match REAL transport, USB topology and VID:PID in gate.env")
        vendor, product = identity.split(":")
        lines.extend((f"DeviceAllow={node} {access}", f"Environment=SMARTLIBRARY_READER_DEVICE={node}"))
        devices.append((node, access))
        rules.append(
            f'ACTION=="add|change", SUBSYSTEM=="{subsystem}", KERNEL=="{Path(node).name}", '
            f'KERNELS=="{topology}", ATTRS{{idVendor}}=="{vendor}", ATTRS{{idProduct}}=="{product}", '
            f'RUN+="/usr/bin/setfacl -m u:{APP}:{access} $devnode"'
        )
    if gpio_node:
        node = gpio_node
        check_device(node, r"/dev/gpiochip[0-9]+", live and args.gpio_device is not None)
        if settings["OUTPUT_MODE"].strip().upper() != "GPIO":
            raise ValueError("GPIO grant requires OUTPUT_MODE=GPIO in gate.env")
        lines.extend((f"DeviceAllow={node} rw", f"Environment=SMARTLIBRARY_GPIO_DEVICE={node}"))
        devices.append((node, "rw"))
        rules.append(
            f'ACTION=="add|change", SUBSYSTEM=="gpio", KERNEL=="{Path(node).name}", '
            f'RUN+="/usr/bin/setfacl -m u:{APP}:rw $devnode"'
        )
    if live:
        if not Path("/usr/bin/setfacl").is_file():
            raise ValueError("Install the acl package to grant explicit device access")
        device_path = r"^DeviceAllow=(/dev/(?:hidraw|ttyUSB|ttyACM|gpiochip)[0-9]+) (?:r|rw)$"
        removed = set(re.findall(device_path, previous, flags=re.MULTILINE)) - {node for node, _ in devices}
        for node in sorted(removed):
            if Path(node).exists():
                run("/usr/bin/setfacl", "-x", f"u:{APP}", node)
        for node, access in devices:
            if Path(node).exists():
                run("/usr/bin/setfacl", "-m", f"u:{APP}:{access}", node)
    content = ("\n".join(lines) + "\n").encode()
    publish(drop_in, content, 0o644)
    publish(root / f"etc/udev/rules.d/90-{APP}.rules", ("\n".join(rules) + "\n").encode(), 0o644)
    if live:
        run("udevadm", "control", "--reload-rules")


def switch_release(base: Path, release: Path, *, live: bool, activate: bool) -> None:
    link = base / "current"
    pending = base / ".next"
    previous = link.readlink() if link.is_symlink() else None
    was_running = activate and subprocess.run(
        ["systemctl", "is-active", "--quiet", UNIT], check=False,
    ).returncode == 0

    def replace(target: Path) -> None:
        pending.unlink(missing_ok=True)
        pending.symlink_to(target, target_is_directory=True)
        os.replace(pending, link)

    replace(release.relative_to(base))
    if not live:
        return
    try:
        run("systemctl", "daemon-reload")
        if activate:
            run("systemctl", "restart", UNIT)
            run("systemctl", "enable", UNIT)
    except (OSError, subprocess.SubprocessError):
        if previous is None:
            link.unlink(missing_ok=True)
        else:
            replace(previous)
        if activate:
            # Hizmet daha önce duruyorsa geri dönüş sırasında yeni bir başlatma yapılmaz.
            restore = "restart" if previous is not None and was_running else "stop"
            try:
                run("systemctl", restore, UNIT)
            except (OSError, subprocess.SubprocessError):
                print("Previous version link restored; service recovery needs attention", file=sys.stderr)
        raise


def install(args: argparse.Namespace) -> None:
    live = args.stage is None
    root = Path("/") if live else args.stage.resolve()
    if live and os.geteuid() != 0:
        raise ValueError("Run system installation as root or use --stage")
    if not live and (root == Path("/") or args.activate):
        raise ValueError("Staging requires a separate root and cannot activate systemd")

    if live and args.install_system_packages:
        install_system_packages(args)
    info, warnings, blockers = system_report(args, live)
    for line in info:
        print(line)
    for line in warnings:
        print(f"Warning: {line}", file=sys.stderr)
    if blockers:
        raise ValueError("; ".join(blockers))

    # Aynı kökte eşzamanlı kurulumları seri hale getirir.
    import fcntl

    base = root / f"opt/{APP}"
    base.mkdir(parents=True, exist_ok=True)
    if live and (base.is_symlink() or base.stat().st_uid != 0 or base.stat().st_mode & 0o022):
        raise ValueError("Installation directory must be controlled by root")
    with (base / ".install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        owner = get_service_account() if live else None
        etc = root / f"etc/{APP}"
        etc.mkdir(parents=True, exist_ok=True)
        if owner is not None:
            os.chown(etc, 0, owner[1])
        etc.chmod(0o750)
        target_env = etc / "gate.env"
        if not target_env.exists():
            config = args.config or SOURCE / ".env.example"
            publish(target_env, config.read_bytes(), 0o640, keep_existing=True, owner=(0, owner[1]) if owner else None)

        for section in ("var/lib", "var/log"):
            path = root / section / APP
            path.mkdir(parents=True, exist_ok=True)
            path.chmod(0o750)
            if owner is not None:
                os.chown(path, *owner)

        hardware = args.hardware or (base / "current/.hardware").is_file()
        release = install_release(base, hardware=hardware)
        if args.activate:
            # Kontrol, etkin sürüm değiştirilmeden ve hizmet kesilmeden uygulanır.
            command = [
                "runuser", "-u", APP, "--", "env", "-i", "PATH=/usr/bin:/bin",
                f"EVENT_QUEUE_PATH=/var/lib/{APP}/events.db",
                f"STATUS_PATH=/var/lib/{APP}/status.json", f"LOG_PATH=/var/log/{APP}/gate.log",
                str(release / "venv/bin/python"), "-m", "gate_controller.preflight",
                "--service", "--env-file", str(target_env),
            ]
            subprocess.run(command, cwd=release, check=True)

        publish(root / f"etc/systemd/system/{UNIT}", (SCRIPT_DIR / UNIT).read_bytes(), 0o644)
        device_overrides(root, args, live, release, target_env, hardware)
        switch_release(base, release, live=live, activate=args.activate)
        print(f"Gate files installed: {base / 'current'}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, help="Seed the configuration on first install")
    parser.add_argument("--hardware", action="store_true", help="Install optional GPIO and serial packages")
    parser.add_argument("--reader-device", help="Grant a named USB serial or hidraw device")
    parser.add_argument("--gpio-device", help="Grant a named gpiochip device")
    parser.add_argument("--check", action="store_true", help="Report OS, architecture and packages without changes")
    parser.add_argument("--install-system-packages", action="store_true", help="Install missing apt packages first")
    parser.add_argument("--activate", action="store_true", help="Enable boot startup and start/restart the service")
    parser.add_argument("--stage", type=Path, help="Install in an isolated filesystem without activation")
    args = parser.parse_args()
    os.umask(0o022)
    try:
        if args.check:
            info, warnings, blockers = system_report(args, args.stage is None)
            print("\n".join(info + [f"Warning: {line}" for line in warnings] + [f"Blocker: {line}" for line in blockers]))
            return 1 if blockers else 0
        install(args)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Gate install failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
