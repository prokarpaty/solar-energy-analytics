# Local Report Library / Локальний архів звітів

## Overview / Огляд

**EN:** Solar Energy Analytics stores generated reports **locally** in `reports/` on the host. The optional Nginx website lets you browse the report archive, filter reports by reporting period or date, and open interactive HTML reports or download PDFs. **No Google API, OAuth token, Google Drive or cloud storage is required.** SMTP email delivery can continue independently.

**UA:** Solar Energy Analytics зберігає звіти **локально** у каталозі `reports/` сервера. Додатковий вебпортал Nginx дозволяє переглядати архів, шукати звіти за датою чи періодом, відкривати інтерактивні HTML-звіти та завантажувати PDF. **Google API, OAuth, Google Drive і хмарне сховище не потрібні.** Надсилання листів через SMTP може працювати незалежно.

## Storage / Зберігання

```text
/opt/solar-energy-analytics/
  reports/
    daily/
    weekly/
    monthly/
    quarterly/
    yearly/
```

**EN — migrated archives:** Existing report directories copied with `rsync -a` or `cp -a` can retain insecure mode `775`. The scheduler requires directories owned by `APP_UID:APP_GID` with private mode `700`. Before starting or upgrading, use `bash deploy.sh --check` to detect problems. If the ownership is already correct, fix modes with `find reports -type d -exec chmod 700 {} +`. Never use `chmod -R 700` on the entire archive; report files should retain their private file permissions. / **Міграція:** Каталоги, скопійовані через `rsync -a` або `cp -a`, можуть зберегти небезпечні права `775`. Планувальник потребує власника `APP_UID:APP_GID` і прав `700` на каталоги. Перевірте `bash deploy.sh --check` перед запуском. Якщо власник правильний, виправте права лише каталогів: `find reports -type d -exec chmod 700 {} +`.

Only existing report files are shown. The portal mounts `reports/` read-only and does not expose `.env`, secrets, database state, raw logs, or configuration. Keep reports/backups private and back them up independently.

## Install on an existing server / Встановлення на чинний сервер

**EN:** Never rerun the full installer over production settings. From the installed project directory:

**UA:** Не запускайте повний майстер повторно поверх робочих налаштувань. У каталозі проєкту:

```bash
cd /opt/solar-energy-analytics
git pull --ff-only origin main
sudo apt install -y apache2-utils
bash scripts/setup_portal_auth.sh
```

The helper creates `secrets/web_htpasswd`, containing a bcrypt password hash. It never stores the plaintext password.

**EN:** Start only the new optional portal containers (not the existing reporting scheduler):

**UA:** Запустіть лише додаткові контейнери порталу (без перезапуску планувальника звітів):

```bash
sudo docker compose -f compose.portal.yaml -p solar-portal config --quiet
sudo docker compose -f compose.portal.yaml -p solar-portal up -d report-api report-web
sudo docker compose -f compose.portal.yaml -p solar-portal ps
```

**EN:** To stop the portal without stopping reporting or emails:

**UA:** Щоб зупинити портал, не вимикаючи звіти та електронну пошту:

```bash
sudo docker compose -f compose.portal.yaml -p solar-portal down
```

## Access / Доступ

By default, the portal listens on **127.0.0.1:8088** (host loopback). From another computer, use an SSH tunnel:

```bash
ssh -L 8088:127.0.0.1:8088 user@your-server
```

Then visit [http://127.0.0.1:8088](http://127.0.0.1:8088) on the client and enter the portal username/password.

**EN:** HTTP Basic Authentication over plain HTTP does not encrypt credentials. For LAN/browser use, place the portal behind HTTPS or access it through VPN/SSH tunnel. Never expose port 8088 directly to the Internet. To change the binding, set `REPORT_WEB_BIND` (default `127.0.0.1`) and `REPORT_WEB_PORT` (default `8088`) in the private `.env` before creating the portal containers. Restrict access using your host firewall.

**UA:** Basic Authentication через звичайний HTTP не шифрує облікові дані. Для доступу з локальної мережі використовуйте HTTPS, VPN або SSH-тунель. Не відкривайте порт 8088 безпосередньо в Інтернет. За потреби задайте `REPORT_WEB_BIND` (типово `127.0.0.1`) і `REPORT_WEB_PORT` (типово `8088`) у приватному `.env` перед запуском. Обмежте доступ брандмауером.

## Scheduled reports without email / Звіти за розкладом без електронної пошти

**EN:** New installations may enable `LOCAL_REPORTS_ENABLED=true` to generate scheduled reports even without SMTP. Existing installations that already send email need no change. The wizard sets up normal email reporting separately. To enable local-only scheduled generation on an existing installation, add the following to the private `.env` (after backing it up):

```dotenv
LOCAL_REPORTS_ENABLED=true
```

Apply changes to the reporting scheduler only in a planned maintenance window: `docker compose -f compose.release.yaml -p solar-energy-analytics up -d --no-build --force-recreate solar-reports`. Do not start a second scheduler for the same state directory.

**UA:** Нові інсталяції можуть увімкнути `LOCAL_REPORTS_ENABLED=true`, щоб звіти створювалися за розкладом навіть без SMTP. Якщо електронні листи вже надсилаються, змінювати нічого не потрібно. Для наявної інсталяції додайте параметр у приватний `.env` після створення резервної копії. Застосовуйте зміни планувальника лише під час запланованого обслуговування; не запускайте другий планувальник з тією самою базою стану.

**EN:** The portal reads files directly from the local archive; it does not need any external services apart from the reporting application's original Home Assistant integration.

**UA:** Портал читає файли безпосередньо з локального архіву; окремих зовнішніх сервісів, крім початкової інтеграції застосунку з Home Assistant, він не потребує.
