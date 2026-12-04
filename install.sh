#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

cd -- "$(dirname -- "$(readlink -f -- "$0")")"

if [[ $# -gt 0 ]]; then
    exec python3 installer/wizard.py "$@"
fi

if [[ "$(id -u)" -eq 0 ]]; then
    echo "[ERROR] Run as a regular user." >&2
    exit 1
fi

if [[ -e .env || -L .env ]]; then
    echo "[ERROR] Existing installation detected." >&2
    echo "Use deploy.sh to manage the installation." >&2
    exit 1
fi

if docker info >/dev/null 2>&1; then
    DOCKER=(docker)
else
    # Fresh Ubuntu users usually lack access to /var/run/docker.sock.
    # Match deploy.sh: use sudo for every Docker operation, not just build.
    sudo -v
    DOCKER=(sudo docker)
fi

bash installer/bootstrap.sh

# Install the hashing utility before the wizard asks for portal credentials.
if ! command -v htpasswd >/dev/null 2>&1; then
    echo "[INFO] Optional web portal requires apache2-utils (htpasswd)."
    read -r -p "Install portal authentication utility? / Встановити утиліту автентифікації порталу? [Y/n]: " answer
    case "${answer:-y}" in
        y|Y|yes|YES|т|Т|так)
            sudo apt-get install -y --no-install-recommends apache2-utils
            ;;
        *)
            echo "[INFO] The portal cannot be enabled without htpasswd."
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
        echo "Portal not started / Портал не запущено"
        exit 0
        ;;
esac

# The portal is independent of the report scheduler. Automatically start it
# when the user enabled it in wizard step 7, then check HTTP before printing URLs.
portal_started=false
if grep -Eq '^REPORT_WEB_ENABLED=true$' .env; then
    if [[ ! -f secrets/web_htpasswd || -L secrets/web_htpasswd ]]; then
        echo "[ERROR] Portal credentials file is missing or invalid: secrets/web_htpasswd" >&2
        exit 1
    fi

    echo
    echo "Starting enabled web portal / Запуск увімкненого вебпорталу..."
    "${DOCKER[@]}" compose -p solar-portal -f compose.portal.yaml up -d report-api report-web
    "${DOCKER[@]}" compose -p solar-portal -f compose.portal.yaml ps

    portal_host="$(sed -n 's/^REPORT_WEB_BIND=//p' .env | tail -n 1)"
    portal_port="$(sed -n 's/^REPORT_WEB_PORT=//p' .env | tail -n 1)"
    portal_host="${portal_host:-127.0.0.1}"
    portal_port="${portal_port:-8088}"

    # The localhost-only default also works from Windows browsers via WSL2.
    # 401 means Basic Auth is active; 200 is acceptable for other auth layers.
    portal_http="000"
    for attempt in 1 2 3 4 5 6 7 8 9 10; do
        portal_http="$(curl --silent --output /dev/null --max-time 3 \
            --write-out '%{http_code}' \
            "http://127.0.0.1:${portal_port}/" || true)"
        if [[ "$portal_http" == "401" || "$portal_http" == "200" ]]; then
            portal_started=true
            break
        fi
        sleep 1
    done

    if [[ "$portal_started" != true ]]; then
        echo "[ERROR] Portal did not become ready (HTTP ${portal_http})." >&2
        echo "Check: ${DOCKER[*]} compose -p solar-portal -f compose.portal.yaml logs --tail=80" >&2
        exit 1
    fi

    echo
    echo "=== WEB PORTAL / ВЕБПОРТАЛ ==="
    echo "Reports / Звіти: http://127.0.0.1:${portal_port}/"
    echo "Live energy / Жива енергія: http://127.0.0.1:${portal_port}/live.html"
    echo "Login with the portal credentials created in step 7."
    echo "Увійдіть з логіном і паролем, створеними на кроці 7."
fi

echo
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
if [[ "$portal_started" == true ]]; then
    echo "Portal is running / Вебпортал працює"
    echo "Reports / Звіти: http://127.0.0.1:${portal_port}/"
    echo "Live energy / Жива енергія: http://127.0.0.1:${portal_port}/live.html"
fi
echo "Management / Керування: bash deploy.sh --help"
