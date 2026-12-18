# Security and incident handling

**STRATA BULGARICA 1.0.0 candidate · 18 December 2026**

This is an operator’s description of controls in the release and the checks still needed for a particular installation. No independent audit, certification or entitlement to handle classified information is claimed.

## Boundaries and threats

| Area | Release behaviour | Operator’s duty |
| --- | --- | --- |
| Public edition | A small allowlisted static directory, with no passwords or subscription publications. Only the connected application accepts enquiries. | Publish only the validated contents of `public/`. Never use the entire project or a private backup as a document root. |
| Accounts | Server-side role and account checks, subscription dates and status checks, and restricted management operations. | Verify each institution and give it a unique, stable name. The exact string identifies its account group. Verify the owner’s identity before initialisation. |
| Shared reading room | Common circulation is the default. A named edition is visible to authorised staff and, after release, enabled subscribers and administrators of that one institution with active access. The server applies the restriction to catalogue, search input, bookmarks, reverse citations and downloads. | Verify the audience before drafting and releasing a commission. Never reassign an old institution name. Revisions cannot change the audience. Shared analytical records retain their own visibility. The restriction cannot recall copies already downloaded. |
| Privileged work | Editors and administrators may approve rendered drafts. Owner permission and a separate explicit release action control the byline. | Keep control of owner credentials and console recovery. Where independent review is promised, record a second person’s review. Role checks alone do not ensure this. |
| External material | Research intake and AI results require review. The optional model dispatcher uses a fixed HTTPS endpoint, rejects redirects and defaults to offline. | Restrict provider configuration to operators. Allow only approved public passages. Never give source content control of tools, disclosure or publication. |
| Storage | SQLite and file checks protect consistency. The backup manifest verifies membership and hashes. | Encrypt the underlying volume and independent backups, limit service and operator access, and retain a trusted external digest. The archive and SQLite files have no built-in application encryption. |

## Authentication and request handling

The application accepts passwords of 14–256 characters. Password verifiers use a fresh 16-byte random salt encoded as hexadecimal, scrypt with N = 16,384, r = 8 and p = 5, and a constant-time comparison. Benchmark the cost under expected concurrent logins before opening external access. Use a password manager and unique, randomly generated credentials. The application does not implement native multi-factor authentication. Protect external administration with an independently configured strong access boundary.

The browser receives an opaque random session identifier. The database holds its SHA-256 digest and a separate anti-forgery value. The cookie is HttpOnly and SameSite Strict. On HTTPS it also has the Secure flag and the `__Host-` prefix. A session expires after eight hours. There is no separate inactivity timeout. A password change, completed reset, account toggle or role reassignment revokes the affected sessions. Reset and invite codes expire after 30 minutes. Verify identity before sharing a code over an approved secure channel. A reset request is recorded for review. In suspected compromise, suspend access immediately instead of waiting for redemption.

The ASGI service compares the Host header with the configured origin authority. POST requests require a matching Origin. Protected POST actions also require the session’s anti-forgery value. Ordinary API requests allow up to 550,000 bytes. The staff upload route has a separate 22,500,000-byte cap and a 16 MiB decoded limit. The service limits field lengths and uses bound database parameters. The application applies a restrictive content security policy, prohibits framing and disables response caching. Verify headers on the final deployed origin, including error responses, downloads and proxy-generated pages.

The application currently permits 360 API requests per observed client address per minute. Anonymous operations have individual limits of 12 per address per five minutes. Login also has a limit of eight per addressable account per five minutes. The container command disables forwarded header interpretation. Behind a reverse proxy the application may therefore see the proxy address for all users. Apply and test appropriate protections at the trusted edge and load-test aggregate limits. Never trust arbitrary forwarded client headers.

## Deployment and recovery

1. Use the exact `STRATA_ORIGIN`, including scheme and any non-default port. Reserve loopback HTTP for local use. Test TLS renewal and the intended public host at the reverse proxy. Restrict direct access to the ASGI port.
2. Keep provider keys outside application files, images, logs and Git. Give each integration separate least-privilege credentials and rotate on staff changes or suspected disclosure. Native cost ceilings apply to this dispatcher only. Monitor any separate collection jobs independently.
3. Restrict OS permissions on the database directory, protected sources, generated editions, recovery console and backup destinations. Verify that only intended files enter the build context. Review pinned dependencies, transitive packages and base images against current advisories. Run `python -m pip check`, `python verify.py` and the regression suite after updates. The local verification script checks selected patterns and paths. It does not scan all history, remote content or dependencies.
4. Take a consistent backup while editorial writes are paused. Keep a separate encrypted copy, record its digest and restore into a fresh isolated directory first. The archive extractor validates and reproduces the database, including authentication state. Before bringing it online, use the application’s offline database restore procedure to clear sessions and reset codes. Reconcile outstanding privacy deletions and any grants revoked since the backup. Check that edition files match their stored digests.
5. Exercise access with two separate test institutions and disabled, expired and active accounts. Recheck access after role changes and withdrawals. Verify that trial accounts cannot retrieve staff drafts or another user’s bookmarks. Do not retain real records in regression fixtures.

## Incident procedure

Report concerns privately to the operator identified in the deployment’s support arrangement. Give the affected release, time, observed impact and a redacted description. Never post credentials or sensitive records to a public issue. Designate an incident contact and deputy before inviting clients.

- Contain the affected service or route. Suspend compromised accounts, revoke sessions, rotate affected secrets and isolate suspect inputs. Preserve relevant evidence with time, provenance, limited access and a chain of custody.
- Determine affected institutions, data, legal roles and likely consequences. Record the time the controller became aware, facts, mitigation, risk assessment and notification decision. Preserve this record even when notification is unnecessary.
- Under GDPR Article 33, a processor informs its controller without undue delay. The controller must notify the competent authority unless a risk to individuals’ rights and freedoms is unlikely. Where required, notify without undue delay and, where feasible, within 72 hours of awareness. Explain delay and supplement missing details in stages. Article 34 additionally requires prompt communication to affected individuals where high risk is likely, subject to its exceptions. Obtain responsible human review and authority for every communication.
- Restore a trusted state, rerun checks, verify balances and publications against independent records and document residual exposure. Review the cause and assign corrective actions and deadlines.

## References

[GDPR, Articles 25, 28 and 32–34](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) · [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) · [OWASP session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [OWASP prompt injection prevention](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html).

Related guidance includes the [administrator guide](ADMIN_GUIDE.md), [privacy notice](PRIVACY_NOTICE.md), [retention policy](DATA_RETENTION_POLICY.md) and [AI oversight policy](AI_USE_AND_HUMAN_OVERSIGHT_POLICY.md).
