"""Offline visual contract and public-link tests, without service credentials."""
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import MagicMock, patch

from components.public_links import PUBLIC_HOME, PRIVACY_URL, TERMS_URL, render_public_links

ROOT = Path(__file__).resolve().parents[1]


def luminance(hex_color):
    values = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
    return sum(v * w for v, w in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(fg, bg):
    high, low = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (high + 0.05) / (low + 0.05)


class GlassUiTests(unittest.TestCase):
    def test_public_links_match_published_pages(self):
        self.assertEqual(PUBLIC_HOME, "https://tanmaychaudhary30.github.io/AnnRaksha-AI/")
        self.assertEqual(PRIVACY_URL, PUBLIC_HOME + "privacy.html")
        self.assertEqual(TERMS_URL, PUBLIC_HOME + "terms.html")
        ui = MagicMock()
        render_public_links(ui)
        ui.markdown.assert_called_once()
        self.assertIn(PRIVACY_URL, ui.markdown.call_args.args[0])
        self.assertIn(TERMS_URL, ui.markdown.call_args.args[0])

    def test_dashboard_primary_action_uses_existing_route(self):
        ui = MagicMock()
        ui.columns.side_effect = lambda sizes: [MagicMock(), MagicMock()]
        ui.session_state = {"farmer_id": "sample", "database": MagicMock()}
        ui.session_state["database"].list_fields.return_value = []
        ui.session_state["database"].list_investigations.return_value = []
        ui.button.return_value = True
        modules = {
            "streamlit": ui,
            "tools.model_client": MagicMock(),
            "components.cards": MagicMock(),
            "components.layout": MagicMock(),
            "services.crop_catalog": MagicMock(),
            "services.database": MagicMock(),
        }
        with patch.dict(sys.modules, modules):
            runpy.run_path(str(ROOT / "views/dashboard.py"))
        ui.switch_page.assert_called_once_with("views/new_investigation.py")
        targets = [item.args[0] for item in ui.page_link.call_args_list]
        self.assertIn("views/case_history.py", targets)
        self.assertIn("views/knowledge_base.py", targets)

    def test_active_sidebar_uses_selected_page_without_replacing_native_links(self):
        ui = MagicMock()
        active, other = MagicMock(), MagicMock()
        active.title, other.title = "Case History", "Dashboard"
        with patch.dict(sys.modules, {"streamlit": ui}):
            namespace = runpy.run_path(str(ROOT / "components/navigation.py"))
            namespace["render_sidebar_navigation"]([other, active], active)
        ui.sidebar.container.assert_called_once_with(key="annraksha_active_nav")
        ui.sidebar.container.return_value.page_link.assert_called_once()
        self.assertIs(ui.sidebar.container.return_value.page_link.call_args.args[0], active)
        ui.sidebar.page_link.assert_called_once()
        self.assertIs(ui.sidebar.page_link.call_args.args[0], other)

    def test_live_glass_panel_hooks_exist_on_form_and_report(self):
        css = (ROOT / "assets/glass.css").read_text(encoding="utf-8")
        self.assertIn("st-key-glass_panel_", css)
        self.assertIn("st-key-annraksha_active_nav", css)
        for file, key in (("new_investigation.py", "glass_panel_crop_images"),
                          ("investigation_results.py", "glass_panel_report"),
                          ("case_history.py", "glass_panel_case_detail")):
            self.assertIn(key, (ROOT / "views" / file).read_text(encoding="utf-8"))

    def test_styles_preserve_native_control_states(self):
        css = (ROOT / "assets/glass.css").read_text(encoding="utf-8")
        for token in ('[aria-selected="true"]', '[aria-current="page"]', ':disabled',
                      ':focus-visible', 'prefers-reduced-motion', 'forced-colors',
                      'overflow-x: auto', 'max-width: 768px'):
            self.assertIn(token, css)

    def test_color_endpoints_for_critical_labels(self):
        # Check the authored gradient endpoints, rather than claiming a full live
        # accessibility audit of framework-specific styles.
        for text, surface in (
            ("#ffffff", "#367252"), ("#ffffff", "#216747"),
            ("#ffffff", "#286747"), ("#ffffff", "#194d35"), ("#ffffff", "#123c2c"),
            ("#ffffff", "#164c34"), ("#f0f8f2", "#3b7456"),
            ("#f0f8f2", "#216246"), ("#455a50", "#edf2ed"),
            ("#455a50", "#f7faf7"), ("#4d5a50", "#e3e8e3"),
            ("#66470f", "#fff5d9"), ("#842b25", "#fff0ee"),
        ):
            self.assertGreaterEqual(contrast(text, surface), 4.5, (text, surface))

    def test_high_depth_layer_has_real_translucency_and_bidirectional_shadows(self):
        css = (ROOT / "assets/glass.css").read_text(encoding="utf-8")
        for token in ("rgba(246,251,247,.28)", "blur(18px) saturate(150%)",
                      "-5px -5px 15px", "inset 4px 5px 11px",
                      "0 0 13px", "prefers-reduced-transparency"):
            self.assertIn(token, css)

    def test_stylesheet_is_loaded_after_existing_accessibility_css(self):
        code = (ROOT / "components/style.py").read_text(encoding="utf-8")
        self.assertIn('"assets" / "glass.css"', code)
        self.assertIn('GLOBAL_CSS + "\\n<style>" + glass_css', code)


if __name__ == "__main__":
    unittest.main()
