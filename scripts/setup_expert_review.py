"""Add expert review storage to the already-provisioned Supabase demo.

Uses the existing ignored connection snippet; only asks for the database
administrator password. No password changes and no existing record updates.
"""
from getpass import getpass
from pathlib import Path
import tomllib

from services.database import DatabaseUnavailableError
from services.postgres import PostgresSettings, PostgresDatabase, connect_postgres

ROOT = Path(__file__).resolve().parents[1]


def settings_from_file():
    config = tomllib.loads((ROOT / ".streamlit/postgres-secrets.toml").read_text(encoding="utf-8"))
    return PostgresSettings(*(config["ANNRAKSHA_POSTGRES_" + key]
                              for key in ("HOST", "USER", "PASSWORD", "CA_PEM"))).validate()


def main():
    print("Additive migration for your existing sample-only AnnRaksha demo database.")
    if input("Type REVIEW to create the expert review table and policies: ") != "REVIEW":
        print("Cancelled.")
        return 1
    password = getpass("Supabase database password (not API key): ")
    if not password:
        print("Password required.")
        return 1
    try:
        settings = settings_from_file()
        with connect_postgres(settings, admin_password=password) as conn:
            with conn.transaction():
                conn.execute("SET LOCAL statement_timeout TO 30000")
                conn.execute((ROOT / "database/expert_review_schema.sql").read_text(encoding="utf-8"))
        db = PostgresDatabase("review-schema-check", settings)
        with db._operation():
            row = db.connection.execute(
                "SELECT row_security_active('annraksha.expert_reviews'::regclass) AS active"
            ).fetchone()
            if not row or not row["active"]:
                raise DatabaseUnavailableError("RLS is not active.")
            if db.connection.execute("SELECT id FROM expert_reviews LIMIT 1").fetchall():
                raise DatabaseUnavailableError("Unscoped read returned a row.")
    except (OSError, ValueError, KeyError, DatabaseUnavailableError):
        print("Expert review migration or restricted check failed. Existing case schema is not modified. Verify private database settings.")
        return 1
    print("Expert review migration and restricted RLS check passed. Existing case records unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
