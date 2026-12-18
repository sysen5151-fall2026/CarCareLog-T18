"""Take an extra snapshot or repair damaged local CarCareLog storage while the site is stopped."""
import argparse
from pathlib import Path
import sqlite3
import stat
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.recovery import RecoveryError, RecoveryManager, service_lock


def storage_path(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("Provide a non-empty storage path.")
    return Path(value)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("action", choices=("backup", "recover", "list"))
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--ledger", type=storage_path, help="single-owner database file")
    source.add_argument("--accounts", type=storage_path, help="account-mode directory containing accounts.sqlite3")
    args = parser.parse_args(argv)
    try:
        manager = RecoveryManager.for_ledger(args.ledger) if args.ledger else RecoveryManager.for_accounts(args.accounts)
        # The lock creates its parent. A mistyped path must not create a workspace.
        # A missing database is recoverable when its existing archive survives.
        try:
            if not stat.S_ISREG(manager.database.stat().st_mode):
                raise RecoveryError("Expected a database file at the selected location.")
        except FileNotFoundError:
            if args.action == "backup" or not manager.archive.is_dir():
                raise RecoveryError("No database here. Check the storage path or use an existing archive.") from None
        with service_lock(manager.archive):
            if args.action == "list":
                generations = manager.generations()
                print("\n".join(str(path) for path in generations) if generations else "No published snapshots.")
            elif args.action == "backup":
                print("Verified snapshot:", manager.snapshot())
            else:
                if not manager.database.exists() and not manager.generations():
                    raise RecoveryError("No database or published snapshot at this location.")
                manager.recover()
                print("Database integrity checked. Any missing or damaged databases were restored.")
    except PermissionError:
        parser.exit(1, "CarCareLog recovery: access denied. Check local storage permissions.\n")
    except (RecoveryError, sqlite3.Error, OSError) as err:
        parser.exit(1, f"CarCareLog recovery: {err}\n")


if __name__ == "__main__":
    main()
