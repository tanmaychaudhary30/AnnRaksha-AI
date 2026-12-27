"""Public informational links, deliberately independent of authentication."""
PUBLIC_HOME = "https://tanmaychaudhary30.github.io/AnnRaksha-AI/"
PRIVACY_URL = PUBLIC_HOME + "privacy.html"
TERMS_URL = PUBLIC_HOME + "terms.html"


def render_public_links(ui) -> None:
    # All URLs are static project-owned public pages. No identity or secret data.
    ui.markdown(
        f"[About AnnRaksha AI]({PUBLIC_HOME}) · "
        f"[Privacy Policy]({PRIVACY_URL}) · [Terms of Service]({TERMS_URL})"
    )
