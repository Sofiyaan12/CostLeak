# Installation

Follow the README quick start. Use Python 3.12 and a Node version supported by the frontend dependencies. The launcher binds only to loopback and refuses occupied ports 8000 and 5173. Stop with Ctrl+C. For development run `python -m pytest -q` and, in frontend, `npm run build` and `npm run lint`. The Python package is a core library; the dashboard requires a repository checkout and frontend dependencies.
