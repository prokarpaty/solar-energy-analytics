# Solar Energy Analytics

**EN:** Solar Energy Analytics is a self-hosted application that automatically generates solar power plant performance reports from **Home Assistant** and **sends them to your email address on a schedule**. Configure the reports once, choose which periods to receive (daily, weekly, monthly, quarterly or yearly), select a local delivery time, and the application handles collection, report generation and SMTP email delivery without requiring you to open a dashboard each day.

The application reads historical energy statistics and optional measurements from Home Assistant: solar production, household consumption, energy imported from or exported to the grid, battery charging and discharging, inverter losses and other available measurements. Each email contains an easy-to-read summary and can include the full **PDF and interactive HTML report**. Missing historical data is shown as incomplete rather than invented. The installer and report interface support **English and Ukrainian**. It is designed and verified with Deye inverters; other naming conventions may require manual sensor mapping.

**UA:** Solar Energy Analytics — це застосунок для власного сервера, який автоматично формує звіти про роботу сонячної електростанції на основі даних **Home Assistant** та **надсилає їх на електронну пошту за розкладом**. Налаштуйте застосунок один раз, оберіть періодичність звітів (щодня, щотижня, щомісяця, щокварталу або щороку) й час надсилання — після цього збір даних, формування звітів і доставлення електронною поштою виконуватимуться автоматично.

Застосунок аналізує історичну статистику та доступні показники Home Assistant: генерацію сонячної енергії, споживання будинку, імпорт і експорт електроенергії, заряд і розряд акумулятора, втрати інвертора та інші вимірювання. Лист містить зрозумілий підсумок, а до нього можуть додаватися **повний PDF-звіт та інтерактивний HTML-звіт**. Відсутні історичні дані позначаються як неповні, а не вигадуються. Майстер встановлення та звіти підтримують **українську й англійську мови**. Рішення перевірене з інверторами Deye; для інших назв датчиків може знадобитися ручне зіставлення.

### How automatic email reporting works / Як працює автоматичне надсилання звітів

| Step / Крок | English | Українська |
|---|---|---|
| 1 | Connect the app to Home Assistant using its URL and an access token. | Підключіть застосунок до Home Assistant за адресою сервера та токеном доступу. |
| 2 | Discover or map the inverter, battery, grid and consumption sensors. | Знайдіть або зіставте датчики інвертора, акумулятора, мережі та споживання. |
| 3 | Choose report types, timezone, delivery times and recipient email addresses; configure SMTP. | Оберіть типи звітів, часовий пояс, час надсилання й адреси одержувачів; налаштуйте SMTP. |
| 4 | At the scheduled time, the scheduler retrieves the completed period's historical statistics. | У запланований час планувальник отримує історичну статистику за завершений період. |
| 5 | The app creates an analytical summary, charts, an HTML report and a PDF document. | Застосунок створює аналітичний підсумок, графіки, HTML-звіт і PDF-документ. |
| 6 | The email is sent through your configured SMTP server; delivery status is recorded to avoid routine duplicates. | Лист надсилається через налаштований SMTP-сервер; статус зберігається для запобігання звичайним дублюванням. |

**EN:** Example: with daily reporting enabled at `08:00` in `Europe/Kyiv`, the application prepares the previous day's energy report and attempts SMTP delivery no earlier than 08:00, subject to statistics availability, rendering and retries. Home Assistant is the data source; the application does not control the inverter or modify its settings. Email reporting is optional: you can also generate reports locally.

**UA:** Приклад: якщо увімкнено щоденний звіт на `08:00` у часовому поясі `Europe/Kyiv`, застосунок підготує звіт за попередній день і спробує надіслати його не раніше 08:00, з урахуванням доступності статистики, створення файлів і можливих повторних спроб. Home Assistant є джерелом даних: застосунок не керує інвертором і не змінює його налаштування. Надсилання листів необов’язкове — звіти можна створювати локально.

**Status / Статус:** v1.0.0 release candidate on `main`; clean installation and production migration validated. The first automatically scheduled delivery on the migrated production version and public GitHub release publication are separate follow-up checks.

**Статус:** кандидат у реліз v1.0.0 у гілці `main`; перевірено чисте встановлення та міграцію робочого сервера. Перше автоматичне надсилання за розкладом після міграції й публікація релізу на GitHub залишаються окремими етапами.

## Screenshots / Скріншоти

The interface offers English and Ukrainian, multiple design themes, a real-time Home Assistant energy view, weather and solar forecasts, and a searchable local report archive. The following screenshots were captured on 4 December 2026. The values are examples from a running installation and will vary by system.  
Інтерфейс підтримує українську й англійську, декілька тем, показники Home Assistant у реальному часі, прогноз погоди й сонячних умов, а також локальний архів звітів. Скріншоти зроблено 4 грудня 2026 року; показники залежать від конкретної установки.

### Live energy dashboard / Жива енергія

Current solar generation, home consumption, grid import/export, Deye-style energy-flow gauges, battery charge and grid status.  
Поточна генерація СЕС, споживання будинку, імпорт/експорт, схема потоків енергії у стилі Deye, заряд АКБ і стан мережі.

![Live energy dashboard — HomeLab Energy](docs/screenshots/live-energy-dashboard.webp)

### Weather and solar outlook / Погода та сонячний прогноз

Live weather, 8-day forecast, solar radiation, UV index, sunrise/sunset times and daylight duration.  
Погода, прогноз на 8 днів, сонячна радіація, УФ-індекс, час сходу та заходу сонця і тривалість дня.

![Weather, solar outlook and daylight chart](docs/screenshots/weather-solar-outlook.webp)

### Energy overview / Огляд енергії

Solar production, grid import/export and period totals grouped by data source.  
Сонячна генерація, імпорт/експорт мережі та показники за періодами з поділом на групи.

![Solar and grid energy overview](docs/screenshots/energy-overview.webp)

### Daily energy and electrical measurements / Денна енергія та електричні вимірювання

Daily consumption and battery usage, per-phase voltage and power for the grid and the house.  
Добове споживання й робота АКБ, пофазні напруги та потужності мережі й будинку.

![Daily energy and three-phase electrical measurements](docs/screenshots/daily-energy-electrical.webp)

### Battery system / Акумуляторна система

Battery-bank state of charge, capacity, health and individual battery measurements.  
Заряд, ємність, стан батарейного банку й показники кожної батареї.

![Battery bank and individual battery measurements](docs/screenshots/battery-system.webp)

### Report library / Архів звітів

Searchable archive of daily, weekly, monthly, quarterly and yearly HTML/PDF reports.  
Архів щоденних, щотижневих, щомісячних, квартальних і річних звітів у форматах HTML/PDF з пошуком.

![Local report archive with daily reports and PDF downloads](docs/screenshots/report-library.webp)

## Example report / Приклад звіту

**EN:** Example of a daily email summary and a detailed analytical report generated automatically from Home Assistant data.

**UA:** Приклад щоденного листа з коротким підсумком та детального аналітичного звіту, автоматично сформованого за даними Home Assistant.

<img width="674" height="949" alt="1" src="https://github.com/user-attachments/assets/39c2bccd-75c0-4f48-9c83-7b03d5be144b" />
<img width="808" height="1114" alt="image" src="https://github.com/user-attachments/assets/43627dcd-fc2c-4f8d-848f-e78484fce66a" />
<img width="793" height="936" alt="image" src="https://github.com/user-attachments/assets/15fff838-640f-48ec-8a76-8ee4e61c5a50" />
<img width="803" height="1074" alt="image" src="https://github.com/user-attachments/assets/3a393d95-cc96-4633-911f-39390d443651" />

**EN:** The screenshots show the November 26, 2026 daily report with generation, consumption, grid import/export, battery charge/discharge, inverter losses and data completeness.

**UA:** На зображеннях наведено щоденний звіт за 26 листопада 2026 року: генерація, споживання, імпорт і експорт із мережі, заряд і розряд АКБ, втрати інвертора та повнота даних.

## Requirements / Вимоги

- Linux (tested with Ubuntu 24.04.5 LTS and clean Ubuntu 26.04.1 LTS on WSL2)
- Docker Engine and Docker Compose v2
- Python 3.10+ for the wizard; PyYAML and `websocket-client` (the bootstrap can offer to install missing Ubuntu/Debian packages using apt and sudo)
- Home Assistant reachable from this machine, with a dedicated long-lived access token and historical recorder statistics
- Optional SMTP account supporting STARTTLS, e.g. Gmail with a Google App Password
- If enabling the local portal: `htpasswd` from `apache2-utils` (the installer offers to install it on apt-based systems)
- At least 3 GiB free disk space for installation preflight; report storage requires additional space

**UA — вимоги:**
- Linux (перевірено на Ubuntu 24.04.5 LTS і Ubuntu 26.04.1 LTS у WSL2).
- Docker Engine і Docker Compose v2.
- Python 3.10+ для майстра встановлення; PyYAML і `websocket-client` (засіб початкового налаштування може запропонувати встановлення пакетів через `apt` і `sudo`).
- Доступ до Home Assistant, довготривалий токен доступу та історична статистика Recorder.
- За потреби — SMTP із підтримкою STARTTLS, наприклад Gmail із паролем застосунку Google.
- Якщо вмикаєте локальний вебпортал — `htpasswd` із пакета `apache2-utils` (майстер може запропонувати встановлення через apt).
- Щонайменше 3 ГіБ вільного місця для перевірки перед встановленням; для зберігання звітів знадобиться додатковий простір.

**EN:** Docker itself is not installed automatically. Run the installer as a regular user with Docker access (directly or through sudo), not as root.

**UA:** Docker не встановлюється автоматично. Запускайте майстер як звичайний користувач із доступом до Docker (безпосередньо або через sudo), а не як root.

## Install / Встановлення

### 1. Prepare Ubuntu / Підготовка Ubuntu

**EN:** On a clean Ubuntu 24.04 host, install the prerequisites for the installation wizard.

**UA:** На новому сервері Ubuntu 24.04 встановіть залежності для майстра налаштування:

```bash
sudo apt update

sudo apt install -y \
  git \
  curl \
  ca-certificates \
  python3 \
  python3-yaml \
  python3-websocket \
  apache2-utils
```

### Install Docker Engine and Compose / Встановлення Docker

**EN:** On Ubuntu 24.04, install Docker Engine and the Compose v2 plugin.

**UA:** В Ubuntu 24.04 встановіть Docker Engine і плагін Compose v2:

```bash
sudo apt update

sudo apt install -y \
  docker.io \
  docker-compose-v2

sudo systemctl enable --now docker
```

**EN:** Verify the installation.

**UA:** Перевірте встановлення:

```bash
sudo docker --version
sudo docker compose version
sudo docker info --format 'Docker Engine: {{.ServerVersion}}'
```

**EN:** If `docker-compose-v2` is unavailable in Ubuntu repositories, follow the [official Docker Engine and Compose guide](https://docs.docker.com/engine/install/ubuntu/). Run the wizard as a regular user; it can use `sudo` for Docker.

**UA:** Якщо пакета `docker-compose-v2` немає в репозиторіях Ubuntu, скористайтеся [офіційною інструкцією Docker](https://docs.docker.com/engine/install/ubuntu/). Запускайте майстер як звичайний користувач — за потреби він може використовувати `sudo` для Docker.

### 2. Verify Home Assistant connectivity / Перевірка Home Assistant

**EN:** Substitute the Home Assistant server's LAN address. The example uses loopback, which only works if Home Assistant runs on the same host.

**UA:** Підставте локальну IP-адресу сервера Home Assistant. Адреса loopback у прикладі працює лише тоді, коли Home Assistant запущено на тому самому сервері.

```bash
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' \
  http://127.0.0.1:8123/api/
```

**EN:** An unauthenticated HTTP `401` confirms the API is reachable; HTTP `000` or a connection error indicates a connectivity issue. On another machine use the actual HA address, not `127.0.0.1`.

**UA:** Відповідь HTTP `401` без авторизації підтверджує доступність API; HTTP `000` або помилка з’єднання свідчить про проблему мережі. На окремому сервері використовуйте справжню адресу Home Assistant, а не `127.0.0.1`.

### 3. Clone and install / Клонування та встановлення

**EN:** This repository is public. **Use HTTPS to clone it—no GitHub account or SSH key is required.** Run these commands in an Ubuntu/Linux terminal (on Windows, open WSL first). SSH is optional for contributors who have configured their GitHub keys.

**UA:** Репозиторій публічний. **Клонуйте його через HTTPS — обліковий запис GitHub і SSH-ключ не потрібні.** Запускайте команди в терміналі Ubuntu/Linux (у Windows спочатку відкрийте WSL). SSH необов’язковий і потрібний лише тим, хто налаштував ключі.

```bash
git clone https://github.com/prokarpaty/solar-energy-analytics.git

cd solar-energy-analytics

bash install.sh
```

**EN:** Follow the English/Ukrainian wizard. It validates Home Assistant access, auto-discovers Deye sensors (with manual editing available), configures the site, optional equipment capacities, branding, report language and timezone, schedules, and optional SMTP. You can test SMTP authentication without sending an email. In Step 7, you can enable the local portal and choose a username and hidden password. The wizard writes a **bcrypt-hashed**, private `secrets/web_htpasswd` file—no separate authentication setup command is needed on a clean install. After validation, `install.sh` offers to build the image (default Yes), **automatically starts and checks the portal if enabled**, prints the access URLs, and separately asks whether to start the reporting scheduler (**default No**). Avoid starting a second scheduler when production already sends the same reports.

**UA:** Двомовний майстер перевіряє Home Assistant, автоматично виявляє датчики Deye (можливе ручне редагування), налаштовує установку, необов’язкові характеристики обладнання, оформлення, мову, часовий пояс, розклади й SMTP. SMTP-автентифікацію можна перевірити без надсилання листа. На кроці 7 можна увімкнути локальний вебпортал, ввести логін і прихований пароль. Майстер створює приватний файл `secrets/web_htpasswd` із **bcrypt-хешем** — вручну налаштовувати авторизацію після чистого встановлення не потрібно. Далі `install.sh` пропонує зібрати образ (типово «Так»), **автоматично запускає й перевіряє портал, якщо його увімкнено**, показує адреси та окремо запитує про запуск планувальника (**типово «Ні»**). Не запускайте другий планувальник, якщо робочий сервер уже надсилає ті самі звіти.

### Gmail SMTP setup / Налаштування Gmail SMTP

**EN:** Gmail SMTP requires a **Google App Password**, not your regular Google account password. Before configuring email delivery:

1. Open [Google Account Security](https://myaccount.google.com/security) and enable **2-Step Verification (2FA)**.
2. Open [Google App Passwords](https://myaccount.google.com/apppasswords), create a password for Solar Energy Analytics, and copy the generated **16-character App Password**. App Passwords are available only for eligible accounts with 2-Step Verification enabled.
3. In the installation wizard, use these SMTP values:

   | Setting | Value |
   |---|---|
   | SMTP host | `smtp.gmail.com` |
   | SMTP port | `587` |
   | STARTTLS | Enabled |
   | Username | Your full Gmail address |
   | Password | **16-character App Password** (not the account password) |
   | From | Your Gmail address |
   | To | The recipient's email address |

4. Test the SMTP connection in the wizard and enable scheduled email reports.

**Important:** The Gmail address is still used as the SMTP **username**. Only the password changes: **regular Google username/password authentication is not supported for this setup**. Never paste the App Password into GitHub, source files or screenshots; store it only through the installer's private secrets configuration.

**UA:** Для надсилання листів через Gmail SMTP потрібен **пароль застосунку Google**, а не звичайний пароль від Google-акаунта. Перед налаштуванням:

1. Відкрийте [Безпека облікового запису Google](https://myaccount.google.com/security) та ввімкніть **двоетапну перевірку (2FA)**.
2. Перейдіть до [Паролів застосунків Google](https://myaccount.google.com/apppasswords), створіть пароль для Solar Energy Analytics і скопіюйте згенерований **16-символьний пароль застосунку**. Ця функція доступна для відповідних облікових записів із увімкненою двоетапною перевіркою.
3. У майстрі встановлення вкажіть SMTP-сервер `smtp.gmail.com`, порт `587`, увімкніть **STARTTLS**; як ім’я користувача введіть **повну адресу Gmail**, а як пароль — **16-символьний пароль застосунку**, а не основний пароль акаунта. Задайте адресу відправника та одержувача.
4. Перевірте SMTP-з’єднання в майстрі й увімкніть надсилання звітів за розкладом.

**Важливо:** Адреса Gmail використовується як **ім’я користувача SMTP**, але звичайний пароль Google для цього налаштування **не використовується**. Не додавайте пароль застосунку до GitHub, вихідного коду або скриншотів; зберігайте його тільки в приватних секретах інсталяції.

### Report delivery times / Час надсилання звітів

**EN:** For each enabled report type, choose an optional local 24-hour send time, e.g. `00:10` (current wizard default). The timezone comes from the wizard. Daily reports cover the previous day; weekly reports cover the previous Monday–Sunday; monthly, quarterly and yearly reports cover the previous completed calendar period. Sending starts no earlier than the later of the chosen time and the recorder-statistics delay (10 minutes by default). Collection, rendering, SMTP availability and retries can delay delivery. Changing send time does not change the period being reported.

**UA:** Для кожного увімкненого типу звіту задайте час надсилання у 24-годинному форматі, наприклад `00:10` (поточне стандартне значення майстра). Використовується обраний часовий пояс. Щоденний звіт охоплює попередній день, щотижневий — попередній тиждень із понеділка до неділі, а щомісячний, щоквартальний і щорічний — відповідний завершений календарний період. Надсилання розпочинається не раніше вибраного часу та затримки накопичення статистики (типово 10 хвилин). Збирання даних, створення звіту, доступність SMTP і повторні спроби можуть відкласти доставлення. Зміна часу надсилання не змінює звітний період.

**EN:** For an existing installation, do not rerun the installer: edit the private `config/schedule.yaml` and add `send_time` for each desired report type.

**UA:** Для наявної інсталяції не запускайте майстер повторно: змініть приватний файл `config/schedule.yaml` і додайте `send_time` для потрібних типів звітів:

```yaml
reports:
  daily:
    enabled: true
    cron: "0 0 * * *"
    period: previous_day
    send_time: "08:00"
```

**EN:** Keep the remaining settings in `config/schedule.yaml`. Back up the file, then run `bash deploy.sh --stop` followed by `bash deploy.sh --start`. Already-queued jobs retain their dispatch/retry times, so review scheduler status before changing an active configuration.

**UA:** Збережіть інші параметри у `config/schedule.yaml`. Створіть резервну копію файлу, потім виконайте `bash deploy.sh --stop` і `bash deploy.sh --start`. Раніше створені завдання зберігають час відправлення та повторних спроб, тому перед зміною активного розкладу перевірте стан планувальника.

**EN:** Private local files are ignored by Git: `.env`, `secrets/`, `config/sensors.yaml`, `config/schedule.yaml`, `config/installation.yaml`, `reports/`, `logs/`, `state/` and `backups/`. Never commit real credentials, reports or SQLite state. The dry run previews configuration without deploying.

**UA:** Приватні локальні файли ігноруються Git: `.env`, `secrets/`, `config/sensors.yaml`, `config/schedule.yaml`, `config/installation.yaml`, `reports/`, `logs/`, `state/` і `backups/`. Ніколи не публікуйте справжні токени, паролі, звіти або базу стану SQLite. Режим попередньої перевірки показує конфігурацію без розгортання.

### Regional electricity shutdown schedules / Регіональні графіки відключень

**EN:** In **Live energy → Grid availability**, the outage widget supports the **24 Ukrainian oblasts plus Kyiv city** (Kyiv city and Kyiv oblast are separate). Choose the region, distribution operator and queue/subgroup. The chosen region and queue are remembered in the browser. Lviv uses the existing Lvivoblenergo schedule; other regions use the public, **unofficial** SvitloPulse regional feed when it provides recognizable operators and planned intervals. Provider queue numbering may differ (including more than 12 groups), so the widget only offers queues reported by the selected operator and a manual queue entry. If the source is offline or no confirmed schedule is published, the timeline says **Schedule unavailable** rather than implying uninterrupted electricity. The source and outage group do **not** guarantee supply at a specific address. Verify your queue at your distribution operator.

**UA:** У розділі **Жива енергія → Наявність електромережі** доступні **24 області України та м. Київ** (Київ і Київська область — окремі варіанти). Оберіть регіон, оператора системи розподілу та чергу/підчергу. Вибір зберігається в браузері. Для Львівщини використовується наявне джерело Львівобленерго, для інших регіонів — відкриті **неофіційні** дані SvitloPulse за їхньої доступності. Нумерація черг різниться залежно від оператора, зокрема черг може бути більше ніж 12. Якщо немає підтвердженого графіка, відображається **Графік недоступний**, а не помилкове повідомлення про наявність світла. Графік черги не гарантує стану живлення за конкретною адресою — перевіряйте належність адреси до черги в оператора.

Data-source caveats / Застереження щодо джерел: [SvitloPulse API](https://svitlopulse.andrewboyko.name/en/api/) · [Lvivoblenergo](https://poweron.loe.lviv.ua/).

### Optional Cloudflare Access → Google → managed users / Cloudflare → Google → керування користувачами

**EN:** The normal portal keeps Nginx Basic Auth. An **optional** second deployment mode lets the first visitor pass **Cloudflare Access**, sign in with a **Google account**, then checks that account against the website's **administrator-managed user database**. The administrator uses **Users** at `https://solar.homelabx.org/users.html` to add people, enable/disable access and assign **Viewer** or **Administrator** roles. Only administrators may manage accounts. Removing or disabling a user takes effect on their next web request; the database is checked each time. The first administrator is created *once* from `GOOGLE_ADMIN_EMAIL`. The application will not silently reset administrator roles during restarts.

**UA:** Звичайний портал і надалі працює з Nginx Basic Auth. Додатковий режим входу: **Cloudflare Access → Google → перевірка дозволу в базі користувачів сайту**. Адміністратор відкриває **Користувачі / Users** за адресою `https://solar.homelabx.org/users.html`, додає адреси Google, призначає ролі **Viewer / Administrator**, вимикає або видаляє доступ. Лише адміністратор може керувати користувачами. Перший адміністратор задається `GOOGLE_ADMIN_EMAIL` при першому запуску, а не при кожному рестарті.

**IMPORTANT / ВАЖЛИВО:** Cloudflare Access and website users are **two independent allowlists**. Existing Cloudflare Access policy currently restricts the site to its owner; newly added website users will **also need admission through Cloudflare Access**. The website admin screen does **not** modify Cloudflare policies. Cloudflare must always be first for public requests. The optional website login also protects direct LAN requests, but direct LAN access would bypass the Cloudflare-first requirement. Before enabling, restrict the origin so only the Cloudflare Tunnel can reach it (for a local tunnel on the same host, use loopback binding), and keep `/oauth2/*` behind the same Access app.

**Google OAuth setup:** In [Google Cloud Auth Platform](https://console.cloud.google.com/auth/clients), create an OAuth client of type **Web application**. Add **exactly** this authorized redirect:

```text
https://solar.homelabx.org/oauth2/callback
```

Configure the consent screen; while Google OAuth is in testing, list each permitted Google account as a test user. Keep the Client Secret private. From the server's repository directory, provision the files with secure permissions:

```bash
cd /opt/solar-energy-analytics
umask 077
mkdir -p secrets state
head -c 32 /dev/urandom > secrets/google_oauth_cookie_secret
read -r -s -p 'Google OAuth Client Secret: ' GOOGLE_SECRET; echo
printf '%s' "$GOOGLE_SECRET" > secrets/google_oauth_client_secret
unset GOOGLE_SECRET
chmod 600 secrets/google_oauth_cookie_secret secrets/google_oauth_client_secret
```

The secret files must be readable by the Docker user configured as `APP_UID:APP_GID`. Store the non-secret Google OAuth **Client ID** and initial admin **email** in your local untracked `.env` file:

```text
GOOGLE_OAUTH_CLIENT_ID=example-id.apps.googleusercontent.com
GOOGLE_ADMIN_EMAIL=the-owner-approved-google-account@example.com
```

**Important:** `GOOGLE_ADMIN_EMAIL` must be a valid Google account able to complete OAuth authentication. Protect and back up `state/google_users.sqlite3` after activation because it contains the authorized users, roles and audit records. Do not put OAuth secrets in Git or chat. The application database is the final allowlist: the Google OAuth component authenticates Google accounts, but **does not authorize them to view the website**.

**Activation (optional, after securing Cloudflare and the origin):**

```bash
cd /opt/solar-energy-analytics
sudo docker compose -p solar-portal -f compose.portal.yaml -f compose.google-auth.yaml config --quiet
sudo docker compose -p solar-portal -f compose.portal.yaml -f compose.google-auth.yaml up -d --no-deps google-auth report-api report-web
sudo docker compose -p solar-portal -f compose.portal.yaml -f compose.google-auth.yaml ps
```

In a **private browser window**, visit `https://solar.homelabx.org/users.html`. Expected flow: Cloudflare Access → Google sign-in → initial administrator's User Management page. Add a viewer's Google account, ensure that user is also permitted through Cloudflare Access, and verify that a Google user not on the website list is denied (HTTP 403). The admin API is `/api/admin/users`; it requires Google authentication, an administrator role and same-origin write protection. Do not share Google OAuth cookie values.

**Rollback / Відновлення:** Existing Nginx Basic Auth credentials remain stored. Use only the base Compose file to restore them:

```bash
cd /opt/solar-energy-analytics
sudo docker compose -p solar-portal -f compose.portal.yaml up -d --no-deps --force-recreate report-api report-web
sudo docker compose -p solar-portal -f compose.portal.yaml -f compose.google-auth.yaml stop google-auth
```

The report scheduler is not restarted. / Планувальник звітів не змінюється.

## Local report archive and Nginx web portal / Локальні звіти та вебпортал Nginx

**EN:** Reports are saved locally in `reports/` on your server. An optional password-protected **Nginx web portal** provides an attractive bilingual report library, with search and filters for daily, weekly, monthly, quarterly, and yearly reports. Open interactive HTML dashboards or download PDFs directly in your browser. **No Google Drive, OAuth, cloud account or Google API is required.** Email reporting remains available independently.

**UA:** Звіти зберігаються локально в каталозі `reports/` сервера. Додатковий захищений паролем **вебпортал Nginx** пропонує двомовний архів із пошуком та фільтрами щоденних, щотижневих, щомісячних, квартальних і річних звітів. Інтерактивні HTML-звіти можна переглядати у браузері, а PDF — завантажувати. **Google Drive, OAuth, хмарний акаунт і Google API не потрібні.** Надсилання листів працює незалежно.

**EN:** The portal is optional and binds to `127.0.0.1:8088` by default. **On a fresh install, enabling it in Step 7 automatically creates credentials and starts the Nginx and API containers after the Docker build**. The installer checks for HTTP `401` (unauthenticated Basic Auth) or `200`, then prints both report-library and live-energy URLs. The separate `scripts/setup_portal_auth.sh` helper is only for manually adding credentials to an existing installation that does not yet have them. Access from another machine via SSH tunnel, VPN or HTTPS reverse proxy; never publish unencrypted Basic Auth directly on the Internet.

**UA:** Портал необов’язковий і типово доступний на `127.0.0.1:8088`. **Під час чистого встановлення крок 7 автоматично створює облікові дані, а після збирання образу інсталятор запускає Nginx та API**. Перевіряється відповідь HTTP `401` (авторизація потрібна) або `200`, після чого відображаються URL архіву звітів і живої енергії. `scripts/setup_portal_auth.sh` потрібний лише для ручного додавання авторизації до старої інсталяції без файлу паролів. Для доступу з іншого пристрою використовуйте SSH-тунель, VPN або HTTPS-проксі; не відкривайте незашифрований Basic Auth в Інтернет.

**[Setup guide / Інструкція з налаштування](docs/LOCAL_REPORT_PORTAL.md)**

### Clean installation walkthrough / Покрокове чисте встановлення

This walkthrough matches the current **`install.sh` → 8-step wizard → Docker build → automatic portal startup → optional scheduler** workflow. / Ця інструкція відповідає актуальній послідовності **`install.sh` → 8 кроків майстра → збирання образу → автоматичний запуск порталу → необов’язковий запуск планувальника**.

| Wizard step | English | Українська |
|---|---|---|
| 1 | Home Assistant URL and long-lived token; authentication checked immediately | Адреса Home Assistant і довготривалий токен; одразу перевіряється доступ |
| 2 | Discover Deye sensor mappings, confirm or edit | Автоматично знайти датчики Deye, підтвердити або відредагувати |
| 3 | Timezone (default `Europe/Kyiv`) and report language | Часовий пояс (`Europe/Kyiv`) та мова звітів |
| 4 | Installation name, optional power/capacity, branding; **panel count not required** | Назва станції, необов’язкові потужності й ємності, оформлення; **кількість панелей не потрібна** |
| 5 | Daily, weekly, monthly, quarterly and yearly schedules, each with a local time (default `00:10`) | Щоденні, щотижневі, щомісячні, квартальні й річні розклади (типово `00:10`) |
| 6 | Optional SMTP, recipient and authentication test **without sending** | Необов’язкові SMTP, одержувач і перевірка входу **без надсилання листа** |
| 7 | Enable portal, choose username (default `solaradmin`), enter and confirm hidden password | Увімкнути вебпортал, обрати логін (типово `solaradmin`), ввести й підтвердити прихований пароль |
| 8 | Review and confirm; private files written | Перевірити й підтвердити; приватні файли збережено |

**Home Assistant URL / Адреса Home Assistant:** On a LAN, use the server's real address and port, for example `http://192.168.1.100:8123`. For a bare **private HTTP** address such as `http://192.168.1.100`, the wizard adds `:8123` automatically. An explicit port or public reverse-proxy URL is not modified. Token input is hidden; do not share it in terminal logs or screenshots. / У локальній мережі використовуйте справжню адресу сервера; `:8123` автоматично додається лише до локальної HTTP-адреси без порту.

**Equipment / Обладнання:** The inverter and battery model, panel count and capacity measurements are not required to complete installation. Omitted values can be added later in the private `config/installation.yaml`. / Моделі обладнання, кількість панелей і числові характеристики не обов’язкові; їх можна внести пізніше.

**Portal password / Пароль порталу:** The wizard accepts a nonempty password and asks for confirmation; the password is not echoed or stored in plaintext. Prefer a long, unique password even though the installer does not impose a 12-character minimum. The bcrypt file is `secrets/web_htpasswd` (regular file, mode `600`), and the secrets directory is private. / Майстер приймає непорожній пароль, приховує введення та зберігає лише bcrypt-хеш. Рекомендовано унікальний надійний пароль; мінімуму в 12 символів немає.

After confirming the wizard, accept **Build Docker image? [Y/n]** to build `solar-energy-analytics:local`. If the portal was enabled, `install.sh` starts `report-api` and `report-web` **without a second portal-start question**, checks the local HTTP endpoint, and prints:

```text
[PASS] Installation completed
Portal is running / Вебпортал працює
Reports / Звіти: http://127.0.0.1:8088/
Live energy / Жива енергія: http://127.0.0.1:8088/live.html
```

The installer asks **Start scheduler? [y/N]** separately. The default **No** is especially important when validating WSL2 or another test machine against a Home Assistant system that already feeds production reports: starting another scheduler may duplicate emails. / Запуск планувальника — окремий крок, типово **Ні**. На тестовій машині не запускайте його, якщо вже є робочий планувальник.

### Verify a successful installation / Перевірка роботи

From the project directory / У каталозі проєкту:

```bash
# Portal (independent Docker Compose project)
docker compose -p solar-portal -f compose.portal.yaml ps

# HTTP 401 is the EXPECTED result before entering portal credentials.
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8088/

# Password file should report "600 regular file".
stat -c '%a %F %n' secrets/web_htpasswd

# Report scheduler (may intentionally be stopped)
bash deploy.sh --status

# Installer syntax and automatic portal startup regression tests
bash -n install.sh
python3 -m unittest discover -s tests -p 'test_installer_portal_launch.py' -v
```

**Fresh Ubuntu Docker permissions / Права Docker у новій Ubuntu:** Installing `docker.io` does not automatically grant a regular user access to the daemon socket. The installer and deployment helper use `sudo docker` when direct Docker access is denied; **you do not need to join the `docker` group**, which grants root-equivalent access. If the Docker image built successfully but an older installer failed at portal startup with `permission denied ... /var/run/docker.sock`, do not rerun the wizard (it intentionally protects the existing `.env`). Instead, from the project directory, use:

**Нова Ubuntu:** Користувач не завжди має доступ до Docker-сокета після встановлення `docker.io`. Інсталятор автоматично використовує `sudo docker` за потреби; **додавати користувача до групи `docker` не потрібно**. Якщо старий інсталятор зібрав образ, але зупинився через помилку доступу до `/var/run/docker.sock`, **не запускайте майстер повторно** — виконайте:

```bash
sudo docker compose -p solar-portal -f compose.portal.yaml up -d report-api report-web
sudo docker compose -p solar-portal -f compose.portal.yaml ps
curl -sS -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8088/
# HTTP 401 before login is expected. The scheduler remains stopped.
```

**Expected / Очікується:** two running portal services; HTTP `401` before browser login; a regular password file with `600` permissions. The browser should then prompt for credentials and display the report library. A fresh installation has **zero archived reports** until reports are generated; an empty archive is not an error. / Два контейнери порталу працюють, HTTP `401` до входу, файл паролів із правами `600`. Новий архів порожній, доки не створено звіти.

The URL `http://127.0.0.1:8088/` is **local to the machine running Docker** (on WSL2, Windows localhost forwarding may make it accessible in the Windows browser). From another workstation, use SSH forwarding or a properly secured HTTPS endpoint; `127.0.0.1` does not mean a public server address. / Адреса `127.0.0.1` є локальною; з іншого пристрою потрібний тунель або захищений HTTPS-доступ.

### Existing installations and portal controls / Наявні інсталяції та керування порталом

**Do not rerun `bash install.sh` on an installed project:** it intentionally refuses to overwrite `.env`. To manage an existing portal independently of the scheduler / **Не запускайте майстер повторно поверх наявної інсталяції** — він не перезаписує `.env`. Керування вебпорталом:

```bash
# Start / Запустити
docker compose -p solar-portal -f compose.portal.yaml up -d report-api report-web

# Status / Стан
docker compose -p solar-portal -f compose.portal.yaml ps

# Logs / Журнали
docker compose -p solar-portal -f compose.portal.yaml logs --tail=100

# Stop portal only / Зупинити лише портал
docker compose -p solar-portal -f compose.portal.yaml down

# Scheduler is separate / Планувальник окремо
bash deploy.sh --status
bash deploy.sh --stop
```

For an **older existing installation without credentials**, first install `apache2-utils` and use `bash scripts/setup_portal_auth.sh` **once**. Do not run that helper after a successful fresh wizard: it refuses to overwrite existing credentials. / Для **старої інсталяції без паролів** виконайте `sudo apt install apache2-utils` та один раз `bash scripts/setup_portal_auth.sh`. Після чистого встановлення цей крок не потрібний.

### Troubleshooting / Усунення несправностей

| Symptom / Ознака | Cause and action / Причина та дія |
|---|---|
| `HTTP 000` and empty `docker compose … ps` | Portal was never started, or no local listener. Run the portal `up -d report-api report-web` command and check logs. / Портал не запущено; запустіть контейнери та перегляньте журнали. |
| `HTTP 401` before login | **Normal** Basic Authentication challenge. Sign in with Step 7 credentials. / **Норма** до введення логіна й пароля. |
| nginx `HTTP 500`, error `pread() ... users ... Is a directory` | Invalid old auth mount: `secrets/web_htpasswd` is a directory. Stop the portal and inspect it; remove it with `rmdir secrets/web_htpasswd` **only if empty**, then run the existing-install auth helper. Current Compose prevents automatic directory creation. / Некоректно змонтований файл авторизації; видаліть лише порожній каталог і створіть файл паролів. |
| Home Assistant `URLError` | Check LAN connectivity and port `8123`, e.g. `curl -I http://192.168.1.100:8123/`. It is generally a network/URL problem, not proof of a bad token. / Перевірте IP, порт і доступність. |
| `APP_UID required` or `APP_GID required` | Missing `.env`: the wizard has not completed. Finish the installation before invoking Compose. / Відсутній `.env` — завершіть майстер. |
| `secrets/web_htpasswd` missing | If this is a fresh install, check whether Step 7 was enabled and completed. For existing installations only, use `setup_portal_auth.sh`. / Перевірте крок 7 або скористайтеся допоміжним скриптом на старій інсталяції. |
| Zero reports in the archive | Expected before any report has been generated. The portal itself does not create report history. / Порожній архів нормальний до генерації звітів. |
| `apt` locked by `unattended-upgrades` | Let the package-manager job finish and retry. Do not delete dpkg lock files or kill the updater. / Дочекайтеся завершення оновлення, не видаляйте lock-файли. |
| Duplicate emails on a test machine | Stop its reporting scheduler with `bash deploy.sh --stop`; keep the web portal running separately. / Зупиніть тестовий планувальник, не вимикаючи портал. |

### Safe WSL2 clean-test reset / Безпечне очищення тестової WSL2 інсталяції

Only for a **disposable test checkout** at `~/solar-clean-test/solar-energy-analytics`. This permanently deletes that checkout's private configuration, secrets, locally generated reports and state; it does not remove Docker itself, SSH keys or a remote Home Assistant server. Do **not** use it against production. / **Лише для тестової копії:** команди незворотно видаляють її конфігурацію, секрети, звіти та стан, але не Docker, SSH-ключі або віддалений Home Assistant. **Не застосовуйте на робочому сервері.**

```bash
set -euo pipefail
APP="$HOME/solar-clean-test/solar-energy-analytics"

for project in solar-portal solar-energy-analytics; do
  mapfile -t ids < <(docker ps -aq --filter "label=com.docker.compose.project=$project")
  if ((${#ids[@]})); then docker rm -f "${ids[@]}"; fi
done

cd "$HOME"
if [[ -d "$APP/.git" && -f "$APP/install.sh" ]]; then
  rm -rf -- "$APP"
else
  echo "Unexpected path, refusing to delete: $APP" >&2
  exit 1
fi
docker image rm solar-energy-analytics:local 2>/dev/null || true

cd "$HOME/solar-clean-test"
git clone https://github.com/prokarpaty/solar-energy-analytics.git
cd solar-energy-analytics
bash install.sh
```

For public installation, HTTPS cloning works without SSH keys. This deliberately does **not** remove unrelated containers, Docker volumes or the Home Assistant Docker container; inspect those separately before deleting anything. / Для публічного встановлення HTTPS-клонування працює без SSH-ключів. Інші контейнери, Docker-томи й Home Assistant цей скрипт не видаляє.

## Operations / Керування

```bash
bash deploy.sh --check
bash deploy.sh --build
bash deploy.sh --start
bash deploy.sh --status
bash deploy.sh --logs
bash deploy.sh --stop
```

**EN:** The release container runs without root privileges, with a read-only root filesystem, dropped Linux capabilities and a 2 GiB memory limit. It uses host networking to reach Home Assistant, so review your host firewall. The commands above respectively validate, build, start, show status, show logs and stop the scheduler.

**UA:** Контейнер працює без прав root, із файловою системою лише для читання, без додаткових можливостей Linux та з обмеженням пам’яті 2 ГіБ. Для доступу до Home Assistant використовується мережа хоста, тому перевірте налаштування брандмауера. Наведені команди відповідно перевіряють конфігурацію, будують образ, запускають сервіс, показують стан і журнали та зупиняють планувальник.

**EN:** To generate a report manually, first configure the installation and build the Docker image.

**UA:** Для ручного формування звіту спочатку налаштуйте застосунок і зберіть Docker-образ.

```bash
sudo docker compose -f compose.release.yaml -p solar-energy-analytics run --rm --no-deps solar-reports \
  python /app/scripts/generate_report.py --type daily

# Substitute the JSON filename generated above:
sudo docker compose -f compose.release.yaml -p solar-energy-analytics run --rm --no-deps solar-reports \
  python /app/scripts/render_report.py /app/reports/daily/solar-daily-YYYY-MM-DD_YYYY-MM-DD.json --language uk
```

**EN:** Each generated bundle contains the source JSON data, interactive HTML, PDF and an integrity manifest. To preview an email without sending it:

**UA:** Кожний сформований комплект містить вихідні дані JSON, інтерактивний HTML, PDF та маніфест цілісності. Щоб переглянути лист без надсилання:

```bash
sudo docker compose -f compose.release.yaml -p solar-energy-analytics run --rm --no-deps solar-reports \
  python /app/scripts/send_report.py /app/reports/daily/solar-daily-YYYY-MM-DD_YYYY-MM-DD.json --language uk --preview
```

## Backup, upgrade and rollback / Резервні копії, оновлення та відновлення

```bash
bash deploy.sh --stop
bash maintenance.sh --backup
bash maintenance.sh --upgrade
# Inspect changes and restart manually only after validation:
bash deploy.sh --check
bash deploy.sh --start
```

**EN:** `maintenance.sh --upgrade` requires a clean Git working tree and upstream branch. It stops the scheduler and creates a backup before updating the source and rebuilding the image. For rollback:

**UA:** `maintenance.sh --upgrade` потребує чистого робочого дерева Git і налаштованої віддаленої гілки. Скрипт зупиняє планувальник і створює резервну копію перед оновленням коду та побудовою образу. Для відкату:

```bash
bash deploy.sh --stop
bash maintenance.sh --rollback
bash deploy.sh --check
```

**EN:** Rollback restores the recorded Git revision and locally tagged Docker image, but **does not automatically restore** archived private configuration or scheduler state. A same-version round trip was tested; rollback between versions and database schema compatibility still need testing. Maintenance backups cover `.env`, `config/`, `secrets/` and `state/`, **not the reports directory**. Back up reports separately, encrypt backups and keep copies off-host.

**UA:** Відкат повертає збережену ревізію Git і локально позначений Docker-образ, але **не відновлює автоматично** приватну конфігурацію чи стан планувальника. Перевірено відновлення в межах тієї самої версії; сумісність схем бази даних і відкат між версіями ще потребують перевірки. Резервні копії скрипта охоплюють `.env`, `config/`, `secrets/` і `state/`, але **не каталог звітів**. Зберігайте звіти окремо, шифруйте резервні копії та тримайте додаткові копії поза сервером.

## CI and security / CI та безпека

**EN:** GitHub Actions validates shell/Python syntax and Docker Compose configuration, builds the image, runs automated tests in a restricted container and scans the image with Trivy. The pipeline blocks **fixable** HIGH/CRITICAL vulnerabilities; findings without available fixes must be reviewed separately. CI uses synthetic credentials and never deploys automatically to the home server.

**UA:** GitHub Actions перевіряє синтаксис shell/Python та конфігурацію Docker Compose, будує образ, запускає автоматизовані тести в обмеженому контейнері й сканує образ через Trivy. Конвеєр блокує **виправні** вразливості рівня HIGH/CRITICAL; проблеми, для яких ще немає виправлень, потребують окремого аналізу. У CI використовуються тестові облікові дані, а автоматичного розгортання на домашньому сервері немає.

## Open-source notice, warranty and support / Відкритий код, гарантії та підтримка

**EN:** Solar Energy Analytics is intended for open-source distribution and is provided **"AS IS"**, without warranty. The authors and contributors do **not** guarantee technical support, maintenance, updates, security fixes or response times. Users are responsible for securing their installation, keeping backups and verifying reports. See the [Software Use Notice and Disclaimer](SOFTWARE_NOTICE.md) for full English and Ukrainian terms. **The notice is not an open-source license**; a separate `LICENSE` file is required to grant reuse and redistribution rights.

**UA:** Solar Energy Analytics планується поширювати з відкритим вихідним кодом. Програмне забезпечення надається **«ЯК Є»**, без гарантій. Автори та учасники проєкту **не гарантують** технічну підтримку, обслуговування, оновлення, виправлення вразливостей або строки відповіді. Користувачі самостійно відповідають за захист системи, резервні копії й перевірку звітів. Повний текст українською та англійською — у [Повідомленні про використання ПЗ та відмову від гарантій](SOFTWARE_NOTICE.md). **Це повідомлення не є відкритою ліцензією**; для надання прав на використання і поширення потрібен окремий файл `LICENSE`.

## Incomplete historical periods / Неповні історичні дані

**EN:** In monthly, quarterly and yearly PDF, HTML and email reports, when hourly Home Assistant data is incomplete, Solar Energy Analytics can display the **sum of measured energy changes in the available hours** marked **“Measured (partial)”** and its coverage percentage. This is **not** a whole-period total; missing hours are never estimated, and unreliable/invalid observed values are not displayed. The underlying dataset still keeps the authoritative full-period `total` unset until validated. Full-period statistics, daily and weekly behavior are unchanged.

**UA:** У місячних, квартальних і річних PDF-, HTML-звітах та листах за неповної історії Home Assistant система може показувати **суму виміряних змін електроенергії за доступні години** з позначкою **«Виміряно (неповні дані)»** та відсотком повноти. Це **не підсумок за весь період**; пропущені години не оцінюються, а ненадійні чи некоректні значення не відображаються. У вихідному наборі даних повний `total` залишається невизначеним, доки його не підтверджено. Повні звіти та поведінка щоденних і щотижневих звітів не змінюються.

## Limitations / Обмеження

- Historical reports depend on the availability, timestamps and completeness of Home Assistant recorder statistics. Missing historical periods are flagged rather than fabricated.
- Configured energy entities must provide compatible cumulative energy statistics. Optional equipment readings/charts vary by installation.
- SMTP acceptance is not an exactly-once guarantee. Delivery marked *unknown* should be reviewed before retrying.
- Source/configuration are bind-mounted; image-only rollback is insufficient.
- CI passing does not constitute a full security audit or a clean-room installation on another machine.
- v1.0.0 publication, cross-version upgrade/rollback validation and review of residual vulnerabilities remain release tasks.

**UA — обмеження:**
- Якість історичних звітів залежить від повноти, часових позначок і доступності статистики Home Assistant Recorder. Пропущені періоди позначаються як неповні, а не вигадуються.
- Датчики енергії мають надавати сумісні накопичувальні статистичні показники. Додаткові графіки залежать від наявного обладнання.
- Підтвердження прийняття листа SMTP не гарантує одноразової доставки. Перед повторним надсиланням перевіряйте статус *unknown*.
- Код і конфігурація підключаються до контейнера через bind mounts; відкат лише Docker-образу недостатній.
- Успішне проходження CI не означає повного аудиту безпеки або перевірки на всіх можливих системах.
- Публікація v1.0.0, перевірка оновлень і відкатів між версіями та аналіз залишкових вразливостей залишаються завданнями релізу.

## Manual year-to-date report / Звіт від початку року

Use a completed local day as the end boundary. This is a **manual** report and does not alter the annual scheduler. For installations that began in July 2026, run:

```bash
python /app/scripts/generate_report.py --type year_to_date --start-date 2026-07-01 --as-of 2026-11-28
python /app/scripts/render_report.py /app/reports/yearly/solar-year_to_date-2026-07-01_2026-11-27.json --language uk
```

The example includes July 1 through November 27, 2026. It never includes uncompleted days or future dates. The HTML/PDF appear in the Yearly portal tab. / Команди формують окремий звіт за 1 липня – 27 листопада 2026 року. Автоматичний річний розклад залишається без змін.

## Per-metric historical start dates / Індивідуальні дати початку статистики

Edit the locally managed `config/sensors.yaml`, adding the optional **top-level** `energy_start_dates` mapping. These dates are local calendar dates in the configured report timezone and must be **explicitly verified**.

```yaml
energy_start_dates:
  grid_export: '2026-09-01'
  # grid_import: '2026-10-15'  # Example only: use the verified exact activation date
```

The July–November 2026 report contains nonzero grid-import observations in September, so do not use a mid-October import activation date without first deciding whether you mean sensor-statistic availability or operational use.

The original **whole-period** coverage, records, raw readings, observed energy and total remain unchanged. The report adds independent per-metric **since activation** hourly coverage, missing-hour and counter-bridged counts; it never fills missing hours, removes earlier observations, or retroactively invents energy.

An activation date after a report's end displays *not active during this reporting period*. Existing reports with no activation fields remain valid. Generate a new JSON report and re-render HTML/PDF to apply new dates; changing config alone does not rewrite archived reports.
