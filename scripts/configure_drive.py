#!/usr/bin/env python3
"""Configure Drive on an existing installation without rerunning the full wizard."""
import getpass
import os
import sys
import warnings
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"installer"))
from drive_wizard import gather, create_private


def enable_archive_in_env(env_path: Path):
    """Atomically enable scheduled generation even when SMTP is disabled."""
    if env_path.is_symlink() or not env_path.is_file():
        raise ValueError("Missing or unsafe .env configuration")
    stat = env_path.stat()
    if stat.st_uid != os.geteuid() or stat.st_mode & 0o077:
        raise ValueError("The .env file must be owned by this user and mode 0600")
    original = env_path.read_text(encoding="utf-8")
    lines = [line for line in original.splitlines()
             if not line.startswith("DRIVE_ARCHIVE_ENABLED=")]
    updated = "\n".join(lines).rstrip("\n") + "\nDRIVE_ARCHIVE_ENABLED=true\n"
    fd, name = tempfile.mkstemp(dir=env_path.parent, prefix=".env.drive-")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            os.fchmod(stream.fileno(),0o600)
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name,env_path)
    finally:
        Path(name).unlink(missing_ok=True)


def main():
    if os.geteuid()==0:
        print("Run as the normal installation owner, not root",file=sys.stderr)
        return 2
    target=ROOT/"secrets/google_drive.json"
    if target.exists() or target.is_symlink():
        print("Google Drive configuration already exists; refusing overwrite")
        return 2
    language=input("Language / Мова: 1) English 2) Українська [1]: ").strip()
    lang="uk" if language=="2" else "en"
    with warnings.catch_warnings():
        warnings.simplefilter("error",getpass.GetPassWarning)
        config=gather(lang,input,getpass.getpass,
            lambda x:x.strip().lower() in ("y","yes","т","так"))
    if not config:
        print("Google Drive not enabled / Google Drive не увімкнено")
        return 0
    try:
        create_private(target,config)
        enable_archive_in_env(ROOT/".env")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    print("[OK] Google Drive OAuth details saved and scheduled report generation enabled")
    print("Use the Drive connection-check command in docs/GOOGLE_DRIVE_PORTAL.md")
    return 0


if __name__=="__main__":
    sys.exit(main())
