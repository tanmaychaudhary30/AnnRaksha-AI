"""Apply additive private beta ledgers and exercise them without retaining test writes."""
from getpass import getpass
from pathlib import Path
from uuid import uuid4

from scripts.setup_expert_review import settings_from_file
from services.database import DatabaseUnavailableError
from services.postgres import connect_postgres

ROOT = Path(__file__).resolve().parents[1]


class RollbackCheck(Exception):
    pass


def check(condition):
    if not condition:
        raise DatabaseUnavailableError("Beta access check failed.")


def verify(settings):
    actor = "beta-check-" + uuid4().hex
    nonce = uuid4().hex
    try:
        with connect_postgres(settings) as conn, conn.transaction():
            conn.execute("SET LOCAL statement_timeout TO 15000")
            conn.execute("SET LOCAL lock_timeout TO 5000")
            # This transaction is always rolled back, including the test admission.
            perms = conn.execute("""
                SELECT current_user = 'annraksha_app' AS role_ok,
                   NOT has_table_privilege(current_user, 'annraksha.beta_members', 'SELECT,INSERT,UPDATE,DELETE')
                   AND NOT has_table_privilege(current_user, 'annraksha.beta_requests', 'SELECT,INSERT,UPDATE,DELETE') AS private_ok
            """).fetchone()
            check(perms and perms["role_ok"] and perms["private_ok"])
            conn.execute("SELECT set_config('annraksha.farmer_id', %s, true)", (actor,))
            check(conn.execute("SELECT annraksha.beta_admit(100) AS ok").fetchone()["ok"])
            check(conn.execute("SELECT annraksha.beta_reserve(%s,1,500,20,1000) AS status", (nonce,)).fetchone()["status"] == "ok")
            check(conn.execute("SELECT annraksha.beta_reserve(%s,1,500,20,1000) AS status", (uuid4().hex,)).fetchone()["status"] == "user")
            conn.execute("SELECT annraksha.beta_release(%s)", (nonce,))
            conn.execute("SELECT set_config('annraksha.farmer_id', %s, true)", ("unadmitted-" + uuid4().hex,))
            check(conn.execute("SELECT annraksha.beta_reserve(%s,1,500,20,1000) AS status", (uuid4().hex,)).fetchone()["status"] == "denied")
            raise RollbackCheck()
    except RollbackCheck:
        return


def main():
    print("Additive public beta migration; keep access restricted while testing.")
    if input("Type BETA to create private quota ledgers: ") != "BETA":
        print("Cancelled.")
        return 1
    password = getpass("Supabase database password (not API key): ")
    if not password:
        print("Password required.")
        return 1
    try:
        settings = settings_from_file()
        with connect_postgres(settings, admin_password=password) as conn, conn.transaction():
            conn.execute("SET LOCAL statement_timeout TO 30000")
            conn.execute((ROOT / "database/public_beta_schema.sql").read_text(encoding="utf-8"))
        verify(settings)
    except (OSError, KeyError, ValueError, DatabaseUnavailableError):
        print("Migration or restricted quota check failed. Keep restricted access; verify private settings and run only before opening beta.")
        return 1
    print("Public beta migration and restricted quota check passed. Test writes rolled back.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
