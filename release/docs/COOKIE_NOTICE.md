# Cookie notice

**STRATA BULGARICA · Review draft · 18 December 2026 · Version 1.0**

The static public pages contain no application advertising, analytics or tracking scripts. Downloading a meeting note creates a file on your device. A separate hosting service may set its own cookies for access or operation. Verify that service’s notice and actual cookies before general release.

| Application cookie | Purpose | Duration |
| --- | --- | --- |
| `__Host-strata` on HTTPS | Maintains a signed-in portal session using an opaque identifier, scoped to this host and the root path | Up to eight hours |
| `strata` on loopback HTTP | Equivalent function for local testing without the Secure flag | Up to eight hours |

Both use HttpOnly and SameSite Strict. The HTTPS cookie also uses Secure. The application stores a digest of the session identifier server-side. Sign out to revoke the current session. Clearing cookies locally removes the browser’s copy. Blocking the session cookie prevents authenticated use. Bookmarks and notification choices are held in the service database.

The proposed classification is strictly necessary for the requested sign-in service, subject to the applicable national implementation of [Directive 2002/58/EC, Article 5(3)](https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX%3A02002L0058-20091219). Assess any optional technology separately and obtain prior consent where required before enabling it. This notice covers the application only.

