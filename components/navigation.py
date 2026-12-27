import streamlit as st


def render_sidebar_brand() -> None:
    st.sidebar.markdown(
        """
        <div class="annraksha-brand">
          <div class="annraksha-brand-mark">अ</div>
          <div>
            <div class="annraksha-brand-name">AnnRaksha AI</div>
            <div class="annraksha-brand-tagline">हर फसल की सेहत, अब AI की नज़र में।</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_navigation(pages: list[st.Page], current_page: st.Page) -> None:
    st.sidebar.markdown(
        '<div class="annraksha-kicker">Platform navigation</div>',
        unsafe_allow_html=True,
    )
    for page in pages:
        # Streamlit's selected Page object is authoritative, not an assumed DOM attribute.
        target = (st.sidebar.container(key="annraksha_active_nav")
                  if page is current_page else st.sidebar)
        target.page_link(
            page,
            label=page.title,
            icon=page.icon,
            width="stretch",
        )
