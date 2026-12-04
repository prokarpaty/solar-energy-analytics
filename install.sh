#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

cd -- "$(dirname -- "$(readlink -f -- "$0")")"

if [[ $# -gt 0 ]]; then
    exec python3 installer/wizard.py "$@"
fi

if [[ "$(id -u)" -eq 0 ]]; then
    echo "[ERROR] Run as a regular user."
    exit 1
fi

if [[ -e .env || -L .env ]]; then
    echo "[ERROR] Existing installation detected."
    echo "Use deploy.sh to manage the installation."
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    sudo -v
fi

bash installer/bootstrap.sh

# Provision optional portal authentication tooling before the interactive wizard
# so fresh installs can create credentials in step 7 without restarting.
if ! command -v htpasswd >/dev/null 2>&1; then
    echo "[INFO] Web portal credentials require apache2-utils (htpasswd)."
    read -r -p "Install portal authentication utility? / Встановити утиліту автентифікації порталу? [Y/n]: " answer
    case "${answer:-y}" in
        y|Y|yes|YES|т|Т|так)
            sudo apt-get install -y --no-install-recommends apache2-utils
            ;;
        *)
            echo "[INFO] Portal configuration will be unavailable until htpasswd is installed."
            ;;
    esac
fi

python3 installer/preflight.py

python3 installer/wizard.py

bash deploy.sh --check

echo
echo "Configuration completed / Налаштування завершено"

read -r -p "Build Docker image? / Зібрати Docker-образ? [Y/n]: " answer

case "${answer:-y}" in
    y|Y|yes|YES|т|Т|так)
        bash deploy.sh --build
        ;;
    *)
        echo "Build skipped / Збірку пропущено"
        exit 0
        ;;
esac

# The web portal is a separate Compose project; building the image alone does
# not start it. Offer to launch it before the scheduler (which stays opt-in).
portal_started=false
if grep -Eq '^REPORT_WEB_ENABLED=true

case "${answer:-n}" in
    y|Y|yes|YES|т|Т|так)
        bash deploy.sh --start
        ;;
    *)
        echo "Scheduler not started / Планувальник не запущено"
        ;;
esac

echo
echo "[PASS] Installation completed"
if [[ "$portal_started" == true ]]; then
    # URL is for a browser on the same computer, including Windows + WSL2.
    portal_port="$(sed -n 's/^REPORT_WEB_PORT=//p' .env | tail -n 1)"
    portal_port="${portal_port:-8088}"
    echo
    echo "=== WEB PORTAL / ВЕБПОРТАЛ ==="
    echo "Reports / Звіти: http://127.0.0.1:${portal_port}/"
    echo "Live energy / Жива енергія: http://127.0.0.1:${portal_port}/live.html"
    echo "Log in with the portal username/password set in step 7."
    echo "Увійдіть з логіном і паролем із кроку 7."
elif grep -Eq '^REPORT_WEB_ENABLED=true
 .env; then
    if [[ ! -f secrets/web_htpasswd || -L secrets/web_htpasswd ]]; then
        echo "[ERROR] Portal credentials file is missing or invalid: secrets/web_htpasswd" >&2
        exit 1
    fi

    read -r -p "Start web portal now? / Запустити вебпортал зараз? [Y/n]: " answer
    case "${answer:-y}" in
        y|Y|yes|YES|т|Т|так)
            docker compose -p solar-portal -f compose.portal.yaml \
                up -d report-api report-web
            portal_started=true
            ;;
        *)
            echo "[INFO] Web portal not started / Вебпортал не запущено"
            ;;
    esac
fi

read -r -p "Start scheduler? / Запустити планувальник? [y/N]: " answer

case "${answer:-n}" in
    y|Y|yes|YES|т|Т|так)
        bash deploy.sh --start
        ;;
    *)
        echo "Scheduler not started / Планувальник не запущено"
        ;;
esac

echo
echo "[PASS] Installation completed"
echo "Management / Керування: bash deploy.sh --help"
 .env; then
    echo "[INFO] Portal configured but not started / Портал налаштовано, але не запущено"
    echo "Start / Запуск: docker compose -p solar-portal -f compose.portal.yaml up -d report-api report-web"
fi
echo "Management / Керування: bash deploy.sh --help"
 .env; then
    if [[ ! -f secrets/web_htpasswd || -L secrets/web_htpasswd ]]; then
        echo "[ERROR] Portal credentials file is missing or invalid: secrets/web_htpasswd" >&2
        exit 1
    fi

    read -r -p "Start web portal now? / Запустити вебпортал зараз? [Y/n]: " answer
    case "${answer:-y}" in
        y|Y|yes|YES|т|Т|так)
            docker compose -p solar-portal -f compose.portal.yaml \
                up -d report-api report-web
            portal_started=true
            ;;
        *)
            echo "[INFO] Web portal not started / Вебпортал не запущено"
            ;;
    esac
fi

read -r -p "Start scheduler? / Запустити планувальник? [y/N]: " answer

case "${answer:-n}" in
    y|Y|yes|YES|т|Т|так)
        bash deploy.sh --start
        ;;
    *)
        echo "Scheduler not started / Планувальник не запущено"
        ;;
esac

echo
echo "[PASS] Installation completed"
echo "Management / Керування: bash deploy.sh --help"
