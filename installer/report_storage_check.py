"""Read-only checks for report storage ownership and private directory modes.

A migrated report archive may have group/world permissions (e.g. 0775).
That archive must be corrected before the scheduler starts generating reports.
"""
import os
import re
import stat
from pathlib import Path

REPORT_TYPES = ("daily", "weekly", "monthly", "quarterly", "yearly")

def read_app_identity(env_path):
    """Read only APP_UID / APP_GID; never print or parse secrets."""
    env_path = Path(env_path)
    if env_path.is_symlink() or not env_path.is_file():
        raise ValueError("Missing or unsafe .env configuration")
    identity = {}
    for line in env_path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"\s*(APP_UID|APP_GID)=(\d+)\s*", line)
        if match:
            identity[match.group(1)] = int(match.group(2))
    if "APP_UID" not in identity or "APP_GID" not in identity:
        raise ValueError("APP_UID and APP_GID must be configured in .env")
    return identity["APP_UID"], identity["APP_GID"]

def check_report_directories(root, uid, gid):
    """Returns actionable, non-secret validation failures. No mutations."""
    root = Path(root)
    reports = root / "reports"
    errors = []
    for directory in (reports, *(reports / period for period in REPORT_TYPES)):
        if not directory.exists() and not directory.is_symlink():
            continue  # The app creates missing directories securely at runtime.
        try:
            info = directory.lstat()
        except OSError:
            errors.append(f"{directory}: unable to inspect directory")
            continue
        if not stat.S_ISDIR(info.st_mode):
            errors.append(f"{directory}: not a regular directory (or is a symlink)")
            continue
        if info.st_uid != uid or info.st_gid != gid:
            errors.append(f"{directory}: expected owner UID:GID {uid}:{gid}")
        if stat.S_IMODE(info.st_mode) & 0o077:
            errors.append(f"{directory}: permissions {stat.S_IMODE(info.st_mode):03o} (required 700)")
    return errors

def check_installation(root):
    root = Path(root)
    uid, gid = read_app_identity(root / ".env")
    return check_report_directories(root, uid, gid)

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    try:
        errors = check_installation(root)
    except (OSError, ValueError):
        print("[FAIL] Report archive configuration invalid")
        raise SystemExit(1)
    if errors:
        print("[FAIL] Report directory permissions (local archive)")
        for error in errors:
            print("  " + error)
        print("  Verify APP_UID/APP_GID in .env before making changes.")
        print("  If directories are already owned by the correct user, fix only their permissions:")
        print("    find reports -type d -exec chmod 700 {} +")
        print("  Do not run recursive chown unless ownership has been verified.")
        raise SystemExit(1)
    print("[PASS] Report directory permissions")
