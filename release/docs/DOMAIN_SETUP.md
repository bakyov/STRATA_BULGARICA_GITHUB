# Domain and TLS

When the owner controls a domain, set a short DNS time to live for the change window. Set its A and, only if reachable, AAAA records to the server. Check both address families and any certificate authority restrictions. Allow public TCP 80 and 443 to the proxy only. Keep the application port on loopback.

Set STRATA_DOMAIN to the bare hostname and STRATA_ORIGIN to the exact https origin without a trailing path in the private .env. Replace example.invalid. Choose one canonical hostname, with a matching certificate. Launch `docker compose --profile https up -d --build`. Caddy obtains and renews the certificate when public validation succeeds. Preserve its data volume. No domain is registered by the project.

Verify HTTP redirection, the certificate chain, renewal storage, the expected origin, the Secure session cookie, rejected cross-origin writes, login, reset and access requests. Monitor expiry and proxy logs with sensitive fields excluded. Roll back DNS and the previous origin together if verification fails. Delay increases to the transport-security lifetime until renewal and recovery have been tested.
