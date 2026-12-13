"""Windows görevli uygulamasının yerel kurulum ve yaşam döngüsü komutları."""

import argparse
import json
import logging
import os
import secrets
import ssl
import subprocess
import sys
import time
import webbrowser
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "backend" / ".staff-runtime"
LISTENER = ROOT / "backend" / "windows-listener.json"


class BusyError(RuntimeError):
    pass


@contextmanager
def lock(name):
    import msvcrt

    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / name).open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise BusyError("Another staff operation already holds the lock") from None
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def active():
    try:
        with lock("service.lock"):
            return False
    except BusyError:
        return True


def read_state():
    try:
        return json.loads((STATE / "server.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def write_state(token, status):
    target = STATE / "server.json"
    pending = STATE / f"{token}.state"
    pending.write_text(json.dumps({"run": token, "pid": os.getpid(), "status": status}), encoding="utf-8")
    for attempt in range(20):
        try:
            pending.replace(target)
            break
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.02)


def setup(args):
    if active():
        raise ValueError("Stop the managed staff application before installing or upgrading")
    if args.lan and args.development:
        raise ValueError("LAN listening requires the secure profile")
    if bool(args.certificate) != bool(args.private_key):
        raise ValueError("Specify both the certificate and private key paths")
    if args.certificate:
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(args.certificate, args.private_key)
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-r",
                    "backend/requirements.txt"], cwd=ROOT, check=True)
    from backend.app.config import DEFAULT_ENV_FILE, load_settings
    from backend.app.database import open_connection
    from backend.app.migrations import SCHEMA_VERSION, require_current_schema, schema_tables, schema_version
    from backend.scripts.init_db import init_db
    from backend.scripts.manage_db import create_snapshot

    profile = "development" if args.development else "secure"
    if not DEFAULT_ENV_FILE.exists() and profile == "secure" and not args.certificate:
        raise ValueError("First secure install requires both site TLS paths")
    try:
        with DEFAULT_ENV_FILE.open("x", encoding="ascii") as stream:
            stream.write(f"STAFF_AUTH_MODE={profile}\nDEVICE_ID=GATE_01\nDEVICE_API_KEY={secrets.token_hex(32)}\n")
    except FileExistsError:
        pass
    settings = load_settings()
    if settings.staff_auth_mode == "development" and args.lan:
        raise ValueError("LAN listening requires the secure profile")

    if not LISTENER.exists():
        if settings.staff_auth_mode == "secure" and not args.certificate:
            raise ValueError("First secure listener setup requires both site TLS paths")
        options = {
            "host": "0.0.0.0" if args.lan else "127.0.0.1",
            "port": args.port,
            "certificate": str(args.certificate.resolve()) if args.certificate else None,
            "private_key": str(args.private_key.resolve()) if args.private_key else None,
        }
        with LISTENER.open("x", encoding="utf-8") as stream:
            json.dump(options, stream, indent=2)
            stream.write("\n")
    elif args.certificate or args.lan or args.port != 8000:
        print("Existing Windows listener configuration retained.")

    database = settings.database_path
    if database.exists():
        with open_connection(database) as conn:
            version = schema_version(conn)
            tables = schema_tables(conn)
        if version > SCHEMA_VERSION:
            raise ValueError("Database schema is newer than the installed application")
        if version < SCHEMA_VERSION and tables:
            backup = STATE / "backups" / (
                "before-upgrade-" + datetime.now(UTC).strftime("%Y%m%d-%H%M%S-%f") + ".sqlite3"
            )
            create_snapshot(database, backup)
            print(f"Pre-upgrade backup verified: {backup}")
    init_db(database, device_id=settings.device_id)
    require_current_schema(database)
    if settings.staff_auth_mode == "secure":
        with open_connection(database) as conn:
            has_staff = conn.execute("SELECT 1 FROM staff_users WHERE is_active = 1 LIMIT 1").fetchone()
        if not has_staff:
            subprocess.run([sys.executable, "-m", "backend.scripts.create_staff", args.staff_user],
                           cwd=ROOT, check=True)
    print("Staff installation ready.")


def listener():
    from backend.app.config import load_settings

    options = json.loads(LISTENER.read_text(encoding="utf-8"))
    host, port = options["host"], options["port"]
    cert, key = options["certificate"], options["private_key"]
    if host not in {"127.0.0.1", "0.0.0.0"} or type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Invalid listener host or port")
    if bool(cert) != bool(key):
        raise ValueError("The server certificate and private key must be configured together")
    secure = load_settings().staff_auth_mode == "secure"
    if host != "127.0.0.1" and not secure:
        raise ValueError("Only the secure profile may listen on the LAN")
    if secure and not cert:
        raise ValueError("Configure site TLS certificate paths in backend/windows-listener.json")
    if cert:
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(cert, key)
    return options


def serve(run):
    import uvicorn
    from logging.handlers import RotatingFileHandler

    class ManagedServer(uvicorn.Server):
        async def on_tick(self, counter):
            if counter == 0:
                write_state(run, "running")
            if (STATE / f"{run}.stop").exists():
                self.should_exit = True
            return await super().on_tick(counter)

    with lock("service.lock"):
        write_state(run, "starting")
        handler = RotatingFileHandler(STATE / "staff.log", maxBytes=1024 * 1024, backupCount=3, encoding="utf-8")
        with closing(handler):
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
            logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
            logger = logging.getLogger("staff.process")
            try:
                options = listener()
                server = ManagedServer(uvicorn.Config(
                    "backend.app.main:app", host=options["host"], port=options["port"],
                    ssl_certfile=options["certificate"], ssl_keyfile=options["private_key"],
                    proxy_headers=False, access_log=False, timeout_graceful_shutdown=5,
                    log_config=None,
                ))
                server.run()
            except (Exception, SystemExit) as exc:
                logger.error("Staff startup or runtime failure: %s", type(exc).__name__)
                write_state(run, "failed")
                return
            finally:
                (STATE / f"{run}.stop").unlink(missing_ok=True)
            write_state(run, "stopped" if server.started else "failed")


def start():
    if active():
        print("Staff application already owns its service lock.")
        return
    listener()
    run = secrets.token_hex(16)
    worker = subprocess.Popen(
        [sys.executable, "-m", "scripts.windows.staff", "serve", run], cwd=ROOT,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        state = read_state()
        if state.get("run") == run and state["status"] == "running":
            print(f"Staff application running (PID {state['pid']}).")
            return
        if worker.poll() is not None:
            break
        time.sleep(0.1)
    # Geciken başlatmayı veya daha sonra hazır olan süreci yalnız kendi kimliği ile durdurur.
    if worker.poll() is None:
        (STATE / f"{run}.stop").touch()
    raise ValueError(f"Staff application did not start. See {STATE / 'staff.log'}")


def stop():
    if not active():
        print("Staff application stopped.")
        return
    state = read_state()
    token = state.get("run", "")
    if len(token) != 32 or any(char not in "0123456789abcdef" for char in token):
        raise ValueError("Staff application has no valid run marker")
    (STATE / f"{token}.stop").touch()
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if not active():
            print("Staff application stopped.")
            return
        time.sleep(0.1)
    raise ValueError("Staff application did not finish graceful shutdown. Review staff.log")


def panel():
    options = listener()
    scheme = "https" if options["certificate"] else "http"
    webbrowser.open(f"{scheme}://127.0.0.1:{options['port']}/")


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    install = commands.add_parser("install")
    install.add_argument("--development", action="store_true")
    install.add_argument("--staff-user", default="gorevli")
    install.add_argument("--certificate", type=Path)
    install.add_argument("--private-key", type=Path)
    install.add_argument("--lan", action="store_true")
    install.add_argument("--port", type=int, default=8000, choices=range(1, 65536), metavar="PORT")
    for name in ("start", "stop", "restart", "status", "check", "panel", "firewall-info"):
        commands.add_parser(name)
    worker = commands.add_parser("serve")
    worker.add_argument("token")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        if args.command == "serve":
            if len(args.token) != 32 or any(char not in "0123456789abcdef" for char in args.token):
                raise ValueError("Invalid run marker")
            serve(args.token)
        elif args.command == "status":
            if active():
                state = read_state()
                print(f"Staff application {state.get('status', 'starting')} (PID {state.get('pid', '?')}).")
            else:
                print("Staff application stopped.")
        elif args.command == "panel":
            panel()
        elif args.command == "check":
            from backend.app.config import load_settings
            from backend.app.migrations import require_current_schema

            listener()
            require_current_schema(load_settings().database_path)
            print("Staff listener and database schema validated.")
        elif args.command == "firewall-info":
            options = listener()
            if options["host"] != "0.0.0.0" or not options["certificate"]:
                raise ValueError("The listener must be explicitly configured for TLS LAN service")
            print(json.dumps({"port": options["port"], "program": sys._base_executable}))
        else:
            with lock("operation.lock"):
                if args.command == "install":
                    setup(args)
                elif args.command == "start":
                    start()
                elif args.command == "stop":
                    stop()
                else:
                    stop()
                    start()
    except Exception as exc:
        print(f"Staff operation failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
