"""Optional bilingual Google Drive OAuth configuration prompts.

Only the application owner should run this wizard. Credentials are kept in
secrets/google_drive.json (0600), never placed in .env or the Git repository.
"""
import json
import os
import re
from pathlib import Path

FOLDER_ID = re.compile(r"^[A-Za-z0-9_-]{10,200}$")


def gather(lang, ask, secret, yesno):
    if lang == "uk":
        print("\nЗбереження звітів на Google Drive (необов’язково).")
        print("Для особистого My Drive використовується OAuth 2.0 refresh token.")
        print("Знадобляться client ID, client secret, refresh token і ID папки Solar/Reports.")
        print("Налаштуйте OAuth-клієнт Google Cloud та дозвольте доступ до Drive.")
        enabled = yesno(ask("Увімкнути синхронізацію з Google Drive? y/N: "))
    else:
        print("\nGoogle Drive report archive (optional).")
        print("Personal My Drive uses an OAuth 2.0 refresh token.")
        print("Prepare a Google Cloud client ID, client secret, refresh token,")
        print("and the destination folder ID for Solar/Reports.")
        enabled = yesno(ask("Enable Google Drive report synchronization? y/N: "))
    if not enabled:
        return None
    client_id = ask("Google OAuth Client ID: ").strip()
    client_secret = secret("Google OAuth Client Secret (hidden): ").strip()
    refresh_token = secret("Google OAuth Refresh Token (hidden): ").strip()
    folder_id = ask("Google Drive Solar/Reports folder ID: ").strip()
    if (not client_id or not client_secret or not refresh_token
            or not FOLDER_ID.fullmatch(folder_id)
            or any(ord(c)<32 for x in (client_id,client_secret,refresh_token) for c in x)):
        raise ValueError("Invalid or missing Google Drive OAuth configuration")
    return {"client_id":client_id, "client_secret":client_secret,
            "refresh_token":refresh_token, "folder_id":folder_id}


def create_private(path:Path, config:dict):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if path.is_symlink() or path.exists():
        raise FileExistsError("Drive credentials already exist; refusing overwrite")
    fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|getattr(os,"O_NOFOLLOW",0),0o600)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as stream:
            os.fchmod(stream.fileno(),0o600)
            json.dump(config,stream,ensure_ascii=False,indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
