# Standalone PostgreSQL edition — integration plan

The existing root application remains the Home Assistant edition. Its Docker Compose files, deployment workflows, sensor configuration, report history, and runtime environment must not be replaced by the standalone implementation.

## Standalone runtime

Host: dedicated Proxmox VM 109 (`solar-standalone-cloud`). The standalone application connects read-only to a Deye inverter over Solarman V5 and stores time-series data in a private PostgreSQL 18 instance. It has its own web portal, report scheduler, preview worker, Cloudflare Access, and report storage. The Deye collector never writes to inverter registers.

Deploy standalone-specific files under `standalone/`, with their own Compose project, configuration examples, dependencies, migrations, and tests. Do not rewire the root `docker-compose.yml`, `compose.portal.yaml`, or Home Assistant deployment workflow to use PostgreSQL. Backends must remain independently deployable.

## Security and data isolation

- Never commit `.env`, encryption keys, Cloudflare tokens, passwords, htpasswd files, private SSH keys, database contents, collected readings, generated reports, preview jobs, internal network inventories, or backup archives.
- Keep PostgreSQL on a Docker internal-only network; expose Nginx only through the localhost-bound Cloudflare tunnel.
- Authenticate frontend and API requests using Cloudflare Access JWT verification with issuer, audience, expiration, and signature checks. Preserve server-side route authorization.
- Read-only Deye polling must coexist with existing Home Assistant connections.
- Preserve current daily, weekly, monthly, quarterly, and annual reporting behavior in the HA edition.

## Validation and release requirements

1. Synchronize the tested standalone source from the private development repository, including its uncommitted changes after they have been reviewed and committed there.
2. Run standalone parser, SQL migration, report, preview, scheduler, authentication, and UI tests.
3. Run the full existing Home Assistant CI suite; neither existing deployment nor its credentials may change.
4. Check the candidate tree for secrets, data, local profile files, and non-redistributable material before publication.
5. Merge to `main` only after both suites pass. Production Home Assistant deployment remains a separate explicit operation.

## Proxmox backup

VM 109 must be added to the existing Proxmox cloud-backup guest selection and its guest-name map, retaining the existing encrypted offsite backup destination, locks, retention rules and restore verification. This hypervisor configuration is maintained outside the application repository.
