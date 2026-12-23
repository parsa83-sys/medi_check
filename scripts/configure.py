"""Generate local Compose configuration without overwriting an existing file."""

import base64, secrets
from pathlib import Path

root = Path(__file__).resolve().parent.parent
path = root / ".env"
if path.exists():
    raise SystemExit(
        ".env already exists; edit it to preserve existing database and encryption keys."
    )
values = {
    "DB_PASSWORD": secrets.token_hex(24),
    "JWT_SECRET": secrets.token_hex(48),
    "DATA_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    "DEMO_MODE": "1",
    "DEMO_PASSWORD": "MediCheck-Demo-2026!",
    "APP_ENV": "development",
    "PUBLIC_ORIGIN": "http://localhost:8000",
    "BOOTSTRAP_ADMIN_PASSWORD": secrets.token_urlsafe(24),
    "ENABLE_OCR": "1",
    "LLM_API_KEY": "",
    "LLM_BASE_URL": "https://api.openai.com/v1",
    "LLM_MODEL": "gpt-4.1-mini",
    "SMTP_HOST": "",
    "SMTP_PORT": "587",
    "SMTP_FROM": "",
    "SMTP_USERNAME": "",
    "SMTP_PASSWORD": "",
}
path.write_text("\n".join(k + "=" + v for k, v in values.items()) + "\n")
path.chmod(0o600)
print("Created .env. Preserve DATA_KEY with database backups.")
