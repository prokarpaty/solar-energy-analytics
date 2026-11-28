"""Upload generated report bundles to an existing Google Drive folder via OAuth refresh token.

Designed for a personal My Drive folder; credentials stay in a private JSON file.
The sync never deletes remote data and only reads local report files.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

REPORT_TYPES = ("daily", "weekly", "monthly", "quarterly", "yearly")
DEST_NAMES = {"daily":"Daily", "weekly":"Weekly", "monthly":"Monthly",
              "quarterly":"Quaterly", "yearly":"Yearly"}
REPORT_NAME = re.compile(r"solar-(daily|weekly|monthly|quarterly|yearly)-\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.(pdf|html|json)")
MANIFEST_NAME = re.compile(r"solar-(daily|weekly|monthly|quarterly|yearly)-\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.manifest\.json")
FOLDER_ID = re.compile(r"[A-Za-z0-9_-]{10,200}")
DRIVE_API = "https://www.googleapis.com/drive/v3"
UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"
LOG = logging.getLogger("drive-sync")


def config_from_file(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing or unsafe OAuth configuration")
    if path.stat().st_mode & 0o077:
        raise ValueError("OAuth configuration must not be readable by other users")
    data = json.loads(path.read_text(encoding="utf-8"))
    required = ("client_id", "client_secret", "refresh_token", "folder_id")
    if not isinstance(data, dict) or any(not isinstance(data.get(k),str) or not data[k].strip() for k in required):
        raise ValueError("Incomplete Google OAuth configuration")
    if not FOLDER_ID.fullmatch(data["folder_id"]):
        raise ValueError("Invalid folder ID")
    return data


class Drive:
    def __init__(self, config:dict):
        self.config = config
        self.session = requests.Session()
        self.token = ""
        self.token_expiry = 0.0

    def refresh(self):
        response = self.session.post("https://oauth2.googleapis.com/token",
            data={"client_id":self.config["client_id"],
                  "client_secret":self.config["client_secret"],
                  "refresh_token":self.config["refresh_token"],
                  "grant_type":"refresh_token"},timeout=20)
        if response.status_code != 200:
            raise RuntimeError("Google OAuth refresh failed; check credentials and consent")
        body=response.json()
        self.token = body["access_token"]
        self.token_expiry=time.monotonic()+max(60,int(body.get("expires_in",3600))-60)

    def call(self,method,url,**kwargs):
        if time.monotonic() >= self.token_expiry:
            self.refresh()
        kwargs["headers"]={**kwargs.get("headers",{}),"Authorization":"Bearer "+self.token}
        response=self.session.request(method,url,timeout=90,**kwargs)
        if response.status_code==401:
            self.refresh()
            kwargs["headers"]["Authorization"]="Bearer "+self.token
            response=self.session.request(method,url,timeout=90,**kwargs)
        if not response.ok:
            raise RuntimeError(f"Google Drive API returned HTTP {response.status_code}")
        return response

    def list_folder(self,parent,name,mime=None):
        # quote string values for Drive's q expression
        n=name.replace("\\","\\\\").replace("'","\\'")
        query=f"'{parent}' in parents and name = '{n}' and trashed = false"
        if mime:
            query+=" and mimeType = '"+mime+"'"
        response=self.call("GET",DRIVE_API+"/files",params={
            "q":query,"fields":"nextPageToken,files(id,name,mimeType,size)",
            "page_size":100,"spaces":"drive","supportsAllDrives":"true",
            "includeItemsFromAllDrives":"true"})
        return response.json().get("files",[])

    def ensure_folder(self,parent,name,aliases=()):
        for candidate in (name,*aliases):
            found=self.list_folder(parent,candidate,"application/vnd.google-apps.folder")
            if found:return found[0]["id"]
        result=self.call("POST",DRIVE_API+"/files",
            params={"fields":"id","supportsAllDrives":"true"},
            json={"name":name,"mimeType":"application/vnd.google-apps.folder",
                  "parents":[parent]}).json()
        return result["id"]

    def update_file(self,folder,file:Path):
        existing=self.list_folder(folder,file.name)
        mime={"pdf":"application/pdf","html":"text/html","json":"application/json"}[file.suffix[1:]]
        size=file.stat().st_size
        for item in existing:
            if item.get("mimeType")==mime and int(item.get("size",-1))==size:
                return False
        # Do not follow symlinks or upload files that were just written.
        if file.is_symlink() or time.time()-file.stat().st_mtime<60:
            return False
        # Stream files without reading full multi-MB HTML/PDF into RAM.
        with file.open("rb") as stream:
            if existing:
                target=existing[0]["id"]
                self.call("PATCH",UPLOAD_API+"/files/"+quote(target,safe=""),
                    params={"uploadType":"media","supportsAllDrives":"true"},
                    headers={"Content-Type":mime},data=stream)
            else:
                # Multipart metadata + media. Reports may exceed the small-file limit;
                # use a resumable session for authenticated, streamed upload.
                start=self.call("POST",UPLOAD_API+"/files",
                    params={"uploadType":"resumable","supportsAllDrives":"true","fields":"id"},
                    headers={"Content-Type":"application/json; charset=UTF-8",
                             "X-Upload-Content-Type":mime,
                             "X-Upload-Content-Length":str(size)},
                    json={"name":file.name,"mimeType":mime,"parents":[folder]})
                upload_url=start.headers.get("Location","")
                if not upload_url.startswith("https://www.googleapis.com/"):
                    raise RuntimeError("Unexpected Google upload session endpoint")
                self.call("PUT",upload_url,headers={"Content-Type":mime,
                           "Content-Length":str(size)},data=stream)
        return True


def sync_once(drive:Drive,root:Path):
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Invalid reports directory")
    root_id=drive.config["folder_id"]
    folders={}
    for period in REPORT_TYPES:
        canonical=DEST_NAMES[period]
        aliases=("Quarterly",) if period=="quarterly" else ()
        # Preserve existing 'Quaterly' directory as provided by the user
        folders[period]=drive.ensure_folder(root_id,canonical,aliases=aliases)
    sent=0
    for period in REPORT_TYPES:
        folder=root/period
        if folder.is_symlink() or not folder.is_dir():
            continue
        for file in sorted(folder.iterdir()):
            match=REPORT_NAME.fullmatch(file.name) or MANIFEST_NAME.fullmatch(file.name)
            if not match or match.group(1)!=period or not file.is_file() or file.is_symlink():
                continue
            if drive.update_file(folders[period],file):
                sent+=1
    return sent


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--once",action="store_true",help="Run synchronization once")
    parser.add_argument("--watch",action="store_true",help="Run every DRIVE_SYNC_INTERVAL seconds")
    parser.add_argument("--check",action="store_true",help="Validate OAuth and Drive folder access only")
    args=parser.parse_args()
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s",level=logging.INFO)
    try:
        config=config_from_file(Path(os.environ.get("GOOGLE_DRIVE_CONFIG","/run/secrets/google_drive.json")))
        drive=Drive(config)
        if args.check:
            resp=drive.call("GET",DRIVE_API+"/files/"+quote(config["folder_id"],safe=""),
                params={"fields":"id,mimeType,name","supportsAllDrives":"true"}).json()
            if resp.get("mimeType")!="application/vnd.google-apps.folder":
                raise ValueError("Configured destination is not a Google Drive folder")
            LOG.info("Google Drive connection verified")
            return 0
        if not args.once and not args.watch:
            parser.error("select --once, --watch or --check")
        root=Path(os.environ.get("REPORT_DIRECTORY","/app/reports"))
        while True:
            try:
                updated=sync_once(drive,root)
                LOG.info("Synchronization completed; %d updated files",updated)
            except Exception:
                LOG.exception("Synchronization failed (credentials and report contents are not logged)")
                if args.once:return 1
            if args.once:return 0
            time.sleep(max(60,int(os.environ.get("DRIVE_SYNC_INTERVAL","900"))))
    except Exception:
        LOG.error("Google Drive sync configuration or authorization failed")
        return 1


if __name__=="__main__":
    sys.exit(main())
