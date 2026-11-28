# Google Drive archive & private web portal / Архів Google Drive та локальний вебпортал

**Status:** Optional feature branch, not yet deployed to production. It must be tested and reviewed before merging into `main`.

## Overview / Огляд

**EN:** Generated report bundles remain on the local host. An independent worker uploads completed PDF, HTML, JSON and integrity-manifest files to Google Drive every 15 minutes by default. The optional Nginx portal provides a searchable, read-only local view of the reports and direct access to PDF and interactive HTML. No public sharing links are created.

**UA:** Сформовані звіти й надалі зберігаються локально. Окремий процес за замовчуванням кожні 15 хвилин завантажує завершені PDF, HTML, JSON і маніфести цілісності на Google Drive. Необов’язковий портал Nginx показує локальний архів звітів із пошуком та переглядом PDF і інтерактивних HTML. Публічні посилання на файли не створюються.

## Expected Google Drive folders / Структура папок

```text
My Drive/
  Solar/
    Reports/           <-- folder ID entered in wizard
      Daily/
      Weekly/
      Monthly/          <-- created if missing
      Quaterly/         <-- existing spelling preserved
      Yearly/
```

Google Drive sync targets the **folder ID**, not the Windows `G:` filesystem path. The existing `Quaterly` spelling is supported intentionally.

## Google OAuth configuration / Налаштування Google OAuth

**EN:** For personal Google Drive, configure **OAuth 2.0 with offline access**. Gmail App Passwords and service-account keys are not supported by this workflow. A practical way to obtain the required refresh token is [Google OAuth 2.0 Playground](https://developers.google.com/oauthplayground/):

1. In [Google Cloud Console](https://console.cloud.google.com/), enable **Google Drive API** in your project and configure the Google Auth Platform consent screen.
2. Create an OAuth client of type **Web application** and add `https://developers.google.com/oauthplayground` as an **authorized redirect URI**.
3. Open OAuth Playground, click the settings gear and select **Use your own OAuth credentials**. Enter your new client ID and client secret.
4. Under Step 1, request `https://www.googleapis.com/auth/drive`; authorize the Google account that owns `My Drive/Solar/Reports`.
5. Under Step 2, exchange the authorization code for tokens and **copy the refresh token**. Do not share this token or the client secret in chat, GitHub, or screenshots.
6. Copy the **folder ID** for `Solar/Reports` from its Google Drive browser URL. The Windows `G:\\` path is not an API folder ID.

**UA:** Для особистого Google Drive використовуйте **OAuth 2.0 з офлайн-доступом**. Пароль застосунку Gmail і ключі сервісного облікового запису тут не використовуються. Щоб отримати refresh token через [Google OAuth Playground](https://developers.google.com/oauthplayground/):

1. У [Google Cloud Console](https://console.cloud.google.com/) увімкніть **Google Drive API** та налаштуйте екран згоди Google Auth Platform.
2. Створіть OAuth-клієнт типу **Web application** і додайте `https://developers.google.com/oauthplayground` до дозволених URI перенаправлення.
3. В OAuth Playground відкрийте налаштування (шестерня), увімкніть **Use your own OAuth credentials** і введіть client ID та client secret.
4. На кроці 1 виберіть дозвіл `https://www.googleapis.com/auth/drive` та авторизуйте Google-акаунт, якому належить папка `My Drive/Solar/Reports`.
5. На кроці 2 обміняйте код авторизації на токени та збережіть **refresh token**. Не публікуйте токен або client secret у чаті, GitHub чи на знімках екрана.
6. Скопіюйте **ідентифікатор папки** `Solar/Reports` з адреси у браузері Google Drive. Шлях Windows `G:\\` не є ідентифікатором папки API.

**EN / UA:** OAuth applications in **Testing** status can have refresh tokens that expire after **seven days**. Review Google Cloud's publishing and verification requirements before relying on unattended archival. / У режимі **Testing** refresh token може втратити чинність через **сім днів**. Перед автоматичною архівацією перевірте вимоги Google до публікації та верифікації OAuth-застосунку.

**Security:** The Drive scope above allows broad access to the account's Drive. Prefer a separate Google account containing only the report archive, and never publish client secrets or refresh tokens. Google Drive does not encrypt report contents with an application-managed encryption key; Google's service-side encryption applies. Configure private access permissions to the target folder.

Retrieve the `Solar/Reports` folder ID from the Google Drive browser URL: `https://drive.google.com/drive/folders/<FOLDER_ID>`.

## Fresh installations / Нові встановлення

`bash install.sh` contains an optional Google Drive section which asks for the OAuth client ID, client secret, refresh token, and destination folder ID. It saves the details in the private `secrets/google_drive.json`; this file is gitignored and not printed.

## Existing installations / Наявні інсталяції

**Do not rerun the full installer** over existing production configuration. Instead, from the repository root, run:

```bash
python3 scripts/configure_drive.py
sudo apt install -y apache2-utils
bash scripts/setup_portal_auth.sh
```

The configuration helper also sets `DRIVE_ARCHIVE_ENABLED=true` in your private `.env`, so scheduled reports are generated even when SMTP is disabled. **After backing up and verifying the existing configuration**, recreate only the existing scheduler container to apply the new environment variable (a plain container restart does not refresh Docker Compose environment settings):

```bash
sudo docker compose -f compose.release.yaml -p solar-energy-analytics up -d --no-build --force-recreate solar-reports
```

For a fresh installation, the wizard writes `DRIVE_ARCHIVE_ENABLED=true` automatically when Google Drive is enabled.

The portal is disabled until you explicitly start it.

## Test connectivity / Перевірка підключення

```bash
cd /opt/solar-energy-analytics
sudo docker compose -f compose.portal.yaml -p solar-portal --profile drive \
  run --rm --no-deps drive-sync python /app/scripts/drive_sync.py --check
```

## One-time upload / Разове завантаження

```bash
sudo docker compose -f compose.portal.yaml -p solar-portal --profile drive \
  run --rm --no-deps drive-sync python /app/scripts/drive_sync.py --once
```

This may upload multiple years of historical data; review available Google Drive storage first. Remote files are not deleted.

## Start portal and sync / Запуск порталу та синхронізації

```bash
sudo docker compose -f compose.portal.yaml -p solar-portal up -d report-api report-web

# If Google Drive is configured, start optional sync as well:
sudo docker compose -f compose.portal.yaml -p solar-portal --profile drive up -d drive-sync
```

Default URL: **http://127.0.0.1:8088** (local loopback only). To access from another LAN device, use an SSH tunnel:

```bash
ssh -L 8088:127.0.0.1:8088 user@your-ha-server
```

Open `http://127.0.0.1:8088` on your client. For permanent LAN exposure set `REPORT_WEB_BIND` in the private `.env` to your server's LAN IP and restrict port 8088 with your host firewall. **HTTP Basic Auth over plain HTTP is not encrypted; use a trusted LAN with additional TLS reverse proxy, or a VPN/SSH tunnel. Never expose this service directly to the Internet.**

The portal reads reports from the local filesystem; Google Drive acts as an independent cloud archive, not as the portal's live backing store. This means the portal works even when Google Drive is unreachable.

## Operational considerations / Експлуатація

- Reports are generated on their schedule when either SMTP delivery or Drive archiving is enabled. Drive uploads are independent of SMTP and do not prevent email delivery when Google Drive is offline.
- Drive sync uploads only files older than 60 seconds to avoid incomplete writes, and checks existing file names and sizes before upload.
- Drive sync doesn't delete cloud files. A same-sized modified report won't be uploaded again; force-refresh requires a future checksum-based sync enhancement.
- Credentials are stored only in `secrets/google_drive.json` with mode 0600. Do not copy them into README, logs or support tickets.
- Back up the local `reports/` directory independently of Google Drive. Verify restores periodically.
- Enable only one sync worker per installation to avoid concurrent duplicate uploads.
