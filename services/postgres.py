"""Opt-in PostgreSQL case storage; RAG remains SQLite.

The app's authenticated subject is trusted server-side. A restricted database
role and transaction-local RLS scope provide defense against missing filters.
No credentials, queries, or driver exception details reach the browser.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
import os
from pathlib import Path
import tempfile

from services.database import Database, DatabaseAccessError, DatabaseUnavailableError
from services.review_access import reviewer_for

ROLE = "annraksha_app"
TABLES = ("farmers", "fields", "investigations", "investigation_images")


def database_backend() -> str:
    value = os.getenv("ANNRAKSHA_DB_BACKEND", "sqlite").strip().lower()
    if value not in {"sqlite", "postgres"}:
        raise DatabaseUnavailableError("Unknown database backend.")
    return value


@dataclass(frozen=True)
class PostgresSettings:
    host: str
    user: str
    password: str = field(repr=False)
    ca_pem: str = field(repr=False)

    @classmethod
    def from_environment(cls):
        values = [os.getenv("ANNRAKSHA_POSTGRES_" + key, "").strip()
                  for key in ("HOST", "USER", "PASSWORD", "CA_PEM")]
        return cls(*values).validate()

    def validate(self):
        import re
        if not re.fullmatch(r"[a-zA-Z0-9.-]+\.pooler\.supabase\.com", self.host):
            raise DatabaseUnavailableError("Configure the Supabase Session pooler host.")
        if not re.fullmatch(r"annraksha_app\.[a-z0-9]+", self.user):
            raise DatabaseUnavailableError("Configure the restricted database role.")
        if not self.password or "-----BEGIN CERTIFICATE-----" not in self.ca_pem:
            raise DatabaseUnavailableError("Database password or TLS root certificate missing.")
        return self


@contextmanager
def connect_postgres(settings: PostgresSettings, *, admin_password: str | None = None):
    """Use the IPv4 Session pooler, verified TLS and bounded requests."""
    settings.validate()
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError:
        raise DatabaseUnavailableError("PostgreSQL driver not installed.") from None
    # libpq reads the certificate while connecting; the temporary file is
    # private and is removed even when the connection fails.
    try:
        with tempfile.TemporaryDirectory(prefix="annraksha-ca-") as tmp:
            ca = Path(tmp) / "root.crt"
            ca.write_text(settings.ca_pem, encoding="ascii")
            user = settings.user if admin_password is None else (
                "postgres." + settings.user.split(".", 1)[1]
            )
            with psycopg.connect(
                host=settings.host, port=5432, dbname="postgres", user=user,
                password=settings.password if admin_password is None else admin_password,
                sslmode="verify-full", sslrootcert=str(ca), gssencmode="disable", connect_timeout=10,
                row_factory=dict_row, autocommit=True, prepare_threshold=None,
            ) as conn:
                yield conn
    except (psycopg.Error, OSError, UnicodeError, ValueError):
        raise DatabaseUnavailableError("Persistent database unavailable or request failed.") from None


class _TransactionAdapter:
    """Adapt our static, parameterized SQLite SQL to psycopg.

    All statements run inside the outer psycopg transaction. Nested CRUD calls
    must not commit or roll it back early.
    """
    def __init__(self, conn):
        self.conn = conn

    def execute(self, query, params=()):
        return self.conn.execute(query.replace("?", "%s"), params)

    def commit(self):
        pass

    def rollback(self):
        pass


class PostgresDatabase(Database):
    backend = "postgres"

    def __init__(self, farmer_id: str, settings: PostgresSettings, *, reviewer_email: str = ""):
        if not farmer_id or not isinstance(farmer_id, str):
            raise DatabaseAccessError("Authenticated farmer required.")
        self._farmer_id = farmer_id
        self._reviewer_email = reviewer_email
        self._settings = settings.validate()
        self.connection = None

    def close(self):
        # Connections are opened and closed per outer CRUD operation.
        pass

    def _begin_write(self):
        # Transaction is already active; PostgreSQL does not need a second BEGIN.
        pass

    def create_field(self, farmer_id, **kwargs):
        from services.public_beta import public_beta_enabled
        if not public_beta_enabled():
            return super().create_field(farmer_id, **kwargs)
        if farmer_id != self._farmer_id or any(len(str(value or "")) > 2000 for value in kwargs.values()):
            raise DatabaseAccessError("Public beta field data exceeds allowed limits.")
        with self._operation():
            self.connection.execute("SELECT pg_advisory_xact_lock(hashtext(?))", ("annraksha-field:" + farmer_id,))
            row = self.connection.execute("SELECT count(*) AS n FROM fields WHERE farmer_id = ?", (farmer_id,)).fetchone()
            if row["n"] >= 5:
                raise DatabaseAccessError("Public beta supports at most five field records per account.")
            return super().create_field(farmer_id, **kwargs)

    def update_farmer(self, farmer_id, **kwargs):
        from services.public_beta import public_beta_enabled
        if public_beta_enabled():
            if kwargs.get("phone") or any(len(str(v or "")) > 200 for v in kwargs.values()):
                raise DatabaseAccessError("Use only short, non-sensitive sample profile details; no phone number.")
            with self._operation():
                # Do not erase a previously saved contact on a beta profile edit.
                kwargs["phone"] = self.get_farmer(farmer_id).get("phone") or ""
                return super().update_farmer(farmer_id, **kwargs)
        return super().update_farmer(farmer_id, **kwargs)

    def ensure_farmer(self, user):
        if str(user.get("id")) != self._farmer_id:
            raise DatabaseAccessError("Authenticated farmer mismatch.")
        return super().ensure_farmer(user)

    @contextmanager
    def _operation(self):
        if self.connection is not None:
            yield
            return
        with connect_postgres(self._settings) as conn:
            with conn.transaction():
                conn.execute("SET LOCAL statement_timeout TO 15000")
                conn.execute("SET LOCAL lock_timeout TO 5000")
                conn.execute("SET LOCAL search_path TO annraksha, pg_catalog")
                conn.execute("SELECT set_config('annraksha.farmer_id', %s, true)",
                             (self._farmer_id,))
                row = conn.execute("""
                    SELECT current_user = 'annraksha_app' AS role_ok,
                           row_security_active('annraksha.farmers'::regclass)
                           AND row_security_active('annraksha.fields'::regclass)
                           AND row_security_active('annraksha.investigations'::regclass)
                           AND row_security_active('annraksha.investigation_images'::regclass)
                           AS rls_ok
                    """).fetchone()
                if not row or not row["role_ok"] or not row["rls_ok"]:
                    raise DatabaseUnavailableError("Restricted database schema is not ready.")
                conn.execute("SELECT set_config('annraksha.reviewer_email', %s, true)",
                             (self._reviewer_email,))
                self.connection = _TransactionAdapter(conn)
                try:
                    yield
                finally:
                    self.connection = None


def open_database(user: dict) -> Database:
    """No silent downgrade, even if the selected backend is broken."""
    if database_backend() == "postgres":
        return PostgresDatabase(str(user["id"]), PostgresSettings.from_environment(),
                                reviewer_email=reviewer_for(user))
    return Database()
