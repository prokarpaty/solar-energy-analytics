#!/usr/bin/env python3
"""Configure Drive on an existing installation without rerunning the full wizard."""
import getpass
import os
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"installer"))
from drive_wizard import gather, create_private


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
    create_private(target,config)
    print("[OK] Google Drive OAuth details stored privately in secrets/google_drive.json")
    print("Use the Drive connection-check command in docs/GOOGLE_DRIVE_PORTAL.md")
    return 0


if __name__=="__main__":
    sys.exit(main())
