"""Provision a new dedicated Supabase capstone schema using private prompts.

Run on your own laptop, not Streamlit. No admin password is saved.
This creates a restricted role and may rotate its password; do not use
against an existing production project.
"""
from getpass import getpass
import json
import os
from pathlib import Path
import secrets

from services.database import DatabaseUnavailableError
from services.postgres import PostgresSettings, connect_postgres, PostgresDatabase

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / ".streamlit" / "postgres-secrets.toml"


def main():
    print("Use a NEW, dedicated free Supabase project for sample data only.")
    print("Copy the Session pooler host (not the direct database host).")
    if OUTPUT.exists():
        print("Private configuration already exists; stop to avoid rotating the app password.")
        return 1
    host = input("Session pooler host: ").strip()
    ref = input("Project reference: ").strip()
    ca = Path(input("Downloaded database CA certificate path: ").strip().strip('"'))
    if input("Type SETUP to provision the private demo schema and login: ") != "SETUP":
        print("Cancelled.")
        return 1
    admin_password = getpass("Supabase database password (not API key): ")
    app_password = secrets.token_urlsafe(40)
    try:
        settings = PostgresSettings(host, "annraksha_app." + ref,
                                    app_password, ca.read_text(encoding="ascii")).validate()
        if not admin_password:
            raise DatabaseUnavailableError("Database admin password missing.")
        from psycopg import sql
        with connect_postgres(settings, admin_password=admin_password) as connection:
            with connection.transaction():
                connection.execute("SET LOCAL statement_timeout TO 30000")
                connection.execute((ROOT / "database" / "postgres_schema.sql").read_text())
                # psycopg composes a quoted literal; never interpolate passwords.
                # Database administrators control server-side query logging.
                connection.execute(sql.SQL("ALTER ROLE annraksha_app LOGIN PASSWORD {}")
                                   .format(sql.Literal(app_password)))
        # Verify restricted login, schema and RLS without inserting any records.
        with PostgresDatabase("setup-check", settings)._operation():
            pass
        pairs = {
            "ANNRAKSHA_DB_BACKEND": "postgres",
            "ANNRAKSHA_POSTGRES_HOST": settings.host,
            "ANNRAKSHA_POSTGRES_USER": settings.user,
            "ANNRAKSHA_POSTGRES_PASSWORD": settings.password,
            "ANNRAKSHA_POSTGRES_CA_PEM": settings.ca_pem,
        }
        OUTPUT.parent.mkdir(exist_ok=True)
        # Exclusive creation; preserve any existing private secrets.
        fd = os.open(OUTPUT, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            for key, value in pairs.items():
                f.write(f"{key} = {json.dumps(value)}\n")
    except (OSError, ValueError, ImportError, DatabaseUnavailableError):
        print("Setup did not finish. Verify the project, password, pooler and CA; "
              "no admin credentials were saved. Schema/role may have been created.")
        return 1
    print("Restricted login and RLS check passed.")
    print("Private Streamlit snippet written to .streamlit/postgres-secrets.toml.")
    print("Do not share, commit or upload this file outside the intended deployment secrets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
