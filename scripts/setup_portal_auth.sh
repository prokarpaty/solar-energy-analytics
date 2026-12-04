#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$(realpath "$0")")/.."
if [[ "$(id -u)" -eq 0 ]]; then
  echo "[ERROR] Run as the installation owner (not root)" >&2
  exit 1
fi
if ! command -v htpasswd >/dev/null; then
  echo "[ERROR] Missing htpasswd. Install with: sudo apt install apache2-utils" >&2
  exit 1
fi
read -r -p "Local portal username [solaradmin]: " user
user="${user:-solaradmin}"
if [[ ! "$user" =~ ^[a-zA-Z0-9_-]{3,40}$ ]]; then
  echo "[ERROR] Username must be 3-40 alphanumeric/-/_ characters" >&2
  exit 1
fi
mkdir -p -m 700 secrets
if [[ -d secrets/web_htpasswd ]]; then
  echo "[ERROR] secrets/web_htpasswd is a directory, not a password file." >&2
  echo "[ERROR] Stop the portal and remove the empty directory with: rmdir secrets/web_htpasswd" >&2
  exit 1
fi
if [[ -e secrets/web_htpasswd || -L secrets/web_htpasswd ]]; then
  echo "[ERROR] secrets/web_htpasswd already exists; not overwriting" >&2
  exit 1
fi
# htpasswd asks for the password interactively and stores a bcrypt hash.
htpasswd -B -c secrets/web_htpasswd "$user"
chmod 600 secrets/web_htpasswd
echo "[OK] Portal credentials saved privately"
