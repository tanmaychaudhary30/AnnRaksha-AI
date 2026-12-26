"""Cold-start routing regression: page execution must follow authentication."""
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from services.database import DatabaseUnavailableError

ROOT = Path(__file__).resolve().parents[1]


class StopRequested(Exception):
    pass


class NavigationBootstrapTests(unittest.TestCase):
    def setUp(self):
        self.ui = MagicMock()
        self.ui.session_state = {}
        self.ui.stop.side_effect = StopRequested
        self.ui.sidebar.button.return_value = False
        self.selected_page = self.ui.navigation.return_value
        self.database = MagicMock()
        self.database.backend = "postgres"
        self.database.ensure_farmer.return_value = {"id": "subject"}
        self.user = {"id": "subject", "email": "sample@example.invalid"}
        self.get_user = MagicMock(return_value=self.user)
        self.gate = MagicMock()
        self.open_db = MagicMock(return_value=self.database)
        self.nav_links = MagicMock()
        self.events = []
        self.ui.navigation.side_effect = self.register
        self.get_user.side_effect = self.authenticate

    def register(self, routes, **kwargs):
        self.events.append("register")
        return self.selected_page

    def authenticate(self):
        self.events.append("auth")
        return self.user

    def run_app(self):
        with patch.dict(sys.modules, {"streamlit": self.ui}), \
                patch("services.auth.get_current_user", self.get_user), \
                patch("services.auth.render_auth_gate", self.gate), \
                patch("services.auth.is_hosted_demo", return_value=True), \
                patch("services.postgres.open_database", self.open_db), \
                patch("components.navigation.render_sidebar_brand"), \
                patch("components.navigation.render_sidebar_navigation", self.nav_links), \
                patch("components.style.apply_global_styles"):
            runpy.run_path(str(ROOT / "app.py"), run_name="__main__")

    def test_no_legacy_discoverable_python_pages(self):
        self.assertEqual(list((ROOT / "pages").glob("*.py")), [])

    def test_cold_case_history_enters_router_before_auth_then_runs(self):
        def run_selected():
            self.assertEqual(self.ui.session_state["farmer_id"], "subject")
            self.assertIs(self.ui.session_state["database"], self.database)
            self.events.append("page")
        self.selected_page.run.side_effect = run_selected
        self.run_app()
        self.assertEqual(self.events, ["register", "auth", "page"])
        self.assertEqual(self.ui.navigation.call_args.kwargs, {"position": "hidden"})
        routes = {call.args[0]: call.kwargs for call in self.ui.Page.call_args_list}
        self.assertEqual(routes["views/case_history.py"]["url_path"], "case_history")
        self.assertTrue(routes["views/dashboard.py"]["default"])
        self.assertEqual(len(routes), 9)
        for path in routes:
            self.assertTrue((ROOT / path).is_file())

    def test_unauthenticated_deep_link_never_runs_view(self):
        self.user = None
        with self.assertRaises(StopRequested):
            self.run_app()
        self.assertEqual(self.events, ["register", "auth"])
        self.gate.assert_called_once()
        self.selected_page.run.assert_not_called()
        self.open_db.assert_not_called()
        self.nav_links.assert_not_called()

    def test_database_failure_never_runs_view(self):
        self.open_db.side_effect = DatabaseUnavailableError("safe")
        with self.assertRaises(StopRequested):
            self.run_app()
        self.selected_page.run.assert_not_called()
        self.ui.error.assert_called_once()

    def test_switch_account_clears_old_session_before_view(self):
        old_db = MagicMock()
        self.ui.session_state.update(database=old_db, farmer_id="other",
                                     pending_follow_up={"secret": "sample"})
        self.run_app()
        old_db.close.assert_called_once()
        self.assertNotIn("pending_follow_up", self.ui.session_state)
        self.assertEqual(self.ui.session_state["farmer_id"], "subject")
