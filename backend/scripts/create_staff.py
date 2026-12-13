"""Yerel görevli hesabını oluşturur ya da yönetir."""

import argparse
import getpass
import warnings
from pathlib import Path

from backend.app.config import DEFAULT_ENV_FILE, load_settings
from backend.app.staff_auth import provision_staff, set_staff_active


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage local staff accounts.")
    parser.add_argument("username")
    parser.add_argument("--env-file", type=Path, default=DEFAULT_ENV_FILE)
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--reset-password", action="store_true")
    operation.add_argument("--disable", action="store_true")
    operation.add_argument("--enable", action="store_true")
    args = parser.parse_args()
    settings = load_settings(args.env_file)

    try:
        if args.disable or args.enable:
            set_staff_active(settings.database_path, args.username, active=args.enable)
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                password = getpass.getpass("Password: ")
                if password != getpass.getpass("Repeat password: "):
                    parser.error("Passwords do not match")
            provision_staff(settings.database_path, args.username, password, reset_password=args.reset_password)
    except (getpass.GetPassWarning, EOFError, KeyboardInterrupt):
        parser.error("A terminal with hidden password input is required")
    except ValueError as exc:
        parser.error(str(exc))
    print("Staff account updated.")


if __name__ == "__main__":
    main()
