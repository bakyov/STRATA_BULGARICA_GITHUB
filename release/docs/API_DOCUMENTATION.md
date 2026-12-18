# Portal API

The ASGI application serves public assets at / and the authenticated reading room at /portal. GET /health returns HTTP 200 with service strata and status ok when the schema is available. The API uses the same origin. Responses are private and marked no-store. There is no cross-origin browser API.

Submit POST requests as UTF-8 JSON objects of strings or URL-encoded fields. The maximum body size is 550,000 bytes. Use the exact configured Origin. Successful login sets an opaque HttpOnly, SameSite Strict cookie for eight hours. HTTPS origins use a Secure host-only cookie. Supply the csrf value obtained from GET /api/me in X-CSRF on every authenticated POST. No token belongs in a URL.

| Route | Request | Result or restriction |
| --- | --- | --- |
| POST /api/access | email, institution, optional plan and note | Local enquiry |
| POST /api/login | email, password | Session cookie |
| POST /api/forgot | email | Generic acknowledgement |
| POST /api/reset | token, password | Single-use code, revokes sessions |
| POST /api/password | current, password | Changes password and signs out |
| POST /api/logout | Empty object | Invalidates this session |
| GET /api/me | Session | User, active term, CSRF token and role-specific data |
| GET /api/search | q, optional kind, confidence and offset | Up to 50 authorised record summaries and a continuation flag |
| GET /api/tool | n from 1 to 20, optional q and offset | Method, chart, matching count and up to 100 records |
| GET /api/record | id | Authorised evidence, history, linked records and editions |
| POST /api/bookmark | category, item | Toggle Saved, Watchlist or My briefings |
| POST /api/preference | alerts | Dashboard only, Watchlist on dashboard or Off |
| GET /api/file | id, ext equal to pdf or html | Checked attachment for an available edition |
| GET /api/sample | name | Internal review copies, staff only, excluded in demo |
| POST /api/analysis | action and fields from the forms returned by /api/me | Staff and editorial permission checks |
| GET /api/edition | id | Staff access to frozen manuscript, source snapshot and file digests |
| POST /api/draft | product, title, period, evidence, optional audience, body and parent id | New immutable manuscript version |
| POST /api/render | id | Staff generate two draft files |
| POST /api/approve | id | Editor or administrator checks rendered copies |
| POST /api/publish | id, consent equal to Release to subscribers, matching audience | Owner approval, freezes released files and archives the preceding release |
| POST /api/archive | id | Editor or administrator withdraws an edition |
| POST /api/invite | email, role, institution as applicable | Administrator creates a user, local managers restricted to their own members |
| POST /api/toggle | email | Suspend or restore eligible account |
| POST /api/role | email, role, institution as applicable | System administrator changes role |
| POST /api/code | email | System administrator issues a 30-minute reset code |
| POST /api/plan | name, state | Enable or retire a plan |
| POST /api/subscription | email, plan, starts, ends, state | Inclusive ISO dates, Active, Suspended or Terminated |
| POST /api/payment | email, reference, euros, billing, channel | Test provider or Bank transfer |
| POST /api/confirm | reference | Manually verify a pending bank entry |
| POST /api/stage | id, stage | Enquiry status |
| POST /api/budget | plan | Economy, Standard, Professional or Extended |
| POST /api/backup | Empty object | Verified database snapshot on host |
| POST /api/sync | Empty object | Private archive intake, disabled for demo |

The final administration routes from /api/role onwards require system administration rights. GET parameters use normal query encoding. The server validates exact option strings returned by the application. Unknown or invalid records can return 404 or 422. Other error codes include 400 for malformed input, 401 for a missing or expired session, 403 for denied access or origin mismatch, 409 for conflicting data or an integrity failure, 413 for excessive size, 429 for throttling and 500 for a service error. API errors carry an English error field.

The default request counters allow 360 API operations per source address per minute, 12 attempts per unauthenticated route per address per five minutes and eight login attempts per email per five minutes. Review trusted proxy settings before external use. Rate-limit counters use hashed subjects. Raw session and activation tokens are never stored.

An empty audience denotes common circulation. Staff can select one exact existing institution name from the institutions array in /api/me. A draft revision inherits its parent’s audience. Changes of audience within the same series are refused. For restricted editions the publication request must explicitly supply the stored audience. The server filters editions before the client can search the collection. The same access rule applies to saved briefings, reverse citations and file retrieval. An inaccessible edition returns 404.

The Python tests exercise a disposable SQLite installation. Run `python -m unittest discover -s tests -p test_portal.py` with httpx installed. Run `node tests/test_portal_ui.js` with Node 22 or later to exercise JavaScript handlers against a loopback service. The separate `python tests/portal_browser.py` test needs Playwright and its Chromium installation. It takes viewport screenshots of the isolated demonstration.

