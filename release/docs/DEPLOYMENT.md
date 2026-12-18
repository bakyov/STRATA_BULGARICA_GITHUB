# Deployment

Use the release directory as the build context. No domain is needed for loopback testing. Compose reads .env if supplied. Keep STRATA_MODEL_ACCESS disabled by default. Put approved private resources in protected/ beside compose.yaml. Grant read and directory traversal only to the application service account, UID 10001 in the image. Never put client files in public/. The container image excludes protected/ and var/. The read-only protected mount supplies the former and the data volume supplies the latter.

```sh
docker compose config --quiet
docker compose build
docker compose run --rm app python app.py owner YOUR_EMAIL
docker compose up -d app
docker compose ps
docker compose exec app python health.py
```

The owner command is for a fresh database. To upgrade an existing installation, take and restore-test a complete backup, record the old image digest, build the new tag and start only the updated application. Verify a login, a rejection across institutions, an evidence lookup and a protected download. A failed health probe requires inspection of the service logs and volume permissions. Restore the earlier image and its matching data before accepting traffic again. Do not use volume removal during a rollback.

The Docker profile uses a read-only root filesystem, a dedicated user, dropped capabilities and a loopback host binding. A separate Caddy profile handles a real HTTPS domain. The local demo must stay on loopback. Outbound payment services, bulk mail, real account self-registration and automatic model expenditure are disabled. The staging rehearsal must use a clean, non-demo database.
