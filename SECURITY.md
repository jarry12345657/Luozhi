# Security

Do not commit local secrets.

The following files are intentionally ignored:

- `.env`
- `.venv/`
- `__pycache__/`

Use `.env.example` as the public template. Put real API keys only in local `.env`.
