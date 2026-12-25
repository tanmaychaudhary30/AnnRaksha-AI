from html import escape

import streamlit as st


def render_page_header(
    title: str,
    subtitle: str,
    *,
    eyebrow: str = "AnnRaksha AI",
) -> None:
    st.markdown(
        (
            '<div class="annraksha-page-header">'
            f'<div class="annraksha-kicker">{escape(eyebrow)}</div>'
            f"<h1>{escape(title)}</h1>"
            f"<p>{escape(subtitle)}</p>"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_status_chip(
    label: str,
    *,
    tone: str = "success",
) -> None:
    tone_class = {
        "success": "",
        "warning": " annraksha-status-warning",
        "danger": " annraksha-status-danger",
    }.get(tone, "")
    st.markdown(
        (
            f'<span class="annraksha-status{tone_class}">'
            f"{escape(label)}</span>"
        ),
        unsafe_allow_html=True,
    )
