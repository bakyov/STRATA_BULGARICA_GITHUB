# Installation and dependency checks

Use a private working directory outside any public document root. Extract the entire distribution before starting. On a shared computer, restrict access to the operating system account running the service. Keep the application, protected files and backup media separate from any web server's static directory.

Python 3.12 on x86-64 is the reference runtime. Use a distribution with SQLite, venv and OpenSSL scrypt support. Run `python setup.py install` from the directory containing app.py. It creates a local virtual environment, installs the pinned dependencies, checks the installed dependency graph and initialises a new or existing database. It creates no named user. Run `python setup.py owner` once, then use `python setup.py start`.

The private local distribution can use packaged wheels on CPython 3.12 for Windows x64 and Linux x86-64 with compatible glibc. A plain source checkout or other supported platform uses the configured Python package index. On Windows use `py -3.12` in place of `python`. Do not run installation as an administrator. A missing wheel, an unresolved dependency or an unsupported Python version is a reason to stop and check the installation log.

For a manual installation, create an isolated environment, activate it, install requirements.txt, run `python -m pip check`, then `python app.py init`. Set up the owner with `python app.py owner YOUR_EMAIL` and start with `python app.py serve`. The QA environment additionally uses httpx 0.28.1, Node.js and Playwright with Chromium. The running service does not depend on these QA tools.
