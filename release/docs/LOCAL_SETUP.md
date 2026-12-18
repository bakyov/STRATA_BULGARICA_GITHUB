# Local setup

**Explore first.** Run `python setup.py demo`. Sign in as a trial reader, then as an institutional administrator and finally as a system administrator. Sign out between roles. Demonstration accounts use example.invalid, their credentials appear only in the terminal, and the fresh database sits under a unique var/demo- directory. Do not copy it into the operational database. Close the terminal with Ctrl+C. Discard these disposable databases using an approved local retention procedure.

**Open the private research workspace.** Run `python setup.py owner`. A hidden password of 14–256 characters is required. Local email is the login identifier. No message is sent. Open http://127.0.0.1:8000/portal. Look under Operations for intake results, Instruments for evidence and Private samples under Publications for unsigned files. Use the same path and `python setup.py start` after the first launch. A demo never exposes these private papers. Do not start both services on the same port.

**Configuration.** STRATA_DB selects the SQLite file. STRATA_ORIGIN must match scheme, host and port exactly. The example environment file is documentation for the native launcher and a template for Compose. Native Python reads the environment of the running process. Run the application from its extracted folder. HEALTH_PORT overrides the loopback probe port. Check `python health.py` from the active virtual environment while the service is running.

**Recovery.** If the owner loses access, stop the server. In a protected terminal with the correct STRATA_DB, run `python app.py recover`, restart, and exchange the one-use code within 30 minutes. This invalidates previous owner sessions. Keep that terminal away from screen recordings and shared logs.
