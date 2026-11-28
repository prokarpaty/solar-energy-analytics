# Live Energy dashboard / Поточні показники енергії

The optional read-only dashboard is available at `/live.html` and is linked from the original report library at `/`. It does **not** replace any report pages, PDFs, historical archives, SMTP delivery, or scheduler.

## Deployment (existing installation)

```bash
cd /opt/solar-energy-analytics
# Review and merge the live-dashboard pull request before pulling main.
git pull --ff-only origin main
sudo docker compose -f compose.portal.yaml -p solar-portal config --quiet
sudo docker compose -f compose.portal.yaml -p solar-portal up -d --no-deps --force-recreate report-api report-web
sudo docker compose -f compose.portal.yaml -p solar-portal ps
curl -u 'YOUR_PORTAL_USER' http://127.0.0.1:8088/api/live
```

Do **not** rerun the installation wizard, expose Docker ports, restart the reporting scheduler or commit `.env`/secrets. Keep Cloudflare Access and the existing web authentication active.

The portal API now uses the existing private `.env` HA_URL and HA_TOKEN_FILE settings. The token file is mounted read-only in the API container. Confirm the token path resolves under `/run/secrets/` and is readable by APP_UID. If HA_URL is set to `http://127.0.0.1:8123`, note that this is **the portal container's** loopback, not the host: use a reachable HA address appropriate to the bridge network, with tightly scoped firewall rules. The scheduler already uses host networking and should remain unchanged.

Data is refreshed about every 10 seconds in the browser; the API caches successful snapshots for 8 seconds. The API returns numerical HA sensors related to energy, Deye, inverters, PV, grid, batteries and temperatures, without attributes, tokens or other HA domains. Home Assistant may not report every sensor at every instant. Readings older than 15 minutes are labelled stale/hidden, not invented. Battery charge/discharge direction is **not inferred** from a sign without a verified sensor convention. Energy flow diagram is indicative, not a power-balance calculation.

## Validation

- Open `/`: all existing report filters, interactive HTML/PDF links, and languages work.
- Open `/live.html`: check solar, house, battery, SoC, grid import/export, search and responsive layout.
- Verify no secrets are exposed via `/api/live`.
- Disconnect Home Assistant temporarily: live page must show unavailable rather than fabricated readings, and the archived reports must still open.
- Check `docker compose -f compose.portal.yaml -p solar-portal logs --tail=80 report-api` on connectivity errors.
- For rollback, revert the feature branch's portal changes and recreate **only** report-api/report-web. The reporting scheduler is not affected.

The home page and live page are protected by the same existing Nginx Basic Auth configuration, behind the user's HTTPS/Cloudflare access layer.
