from html import escape

import streamlit as st


def _metric_card_html(label: str, value: str, detail: str) -> str:
    return (
        '<div class="annraksha-card">'
        f'<div class="annraksha-card-label">{escape(label)}</div>'
        f'<div class="annraksha-card-value">{escape(value)}</div>'
        f'<div class="annraksha-card-detail">{escape(detail)}</div>'
        "</div>"
    )


def render_metric_card(label: str, value: str, detail: str) -> None:
    st.markdown(_metric_card_html(label, value, detail), unsafe_allow_html=True)


def render_metric_cards(cards: list[tuple[str, str, str]]) -> None:
    card_markup = "".join(
        _metric_card_html(label, value, detail)
        for label, value, detail in cards
    )
    st.markdown(
        (
            '<div class="annraksha-metric-grid">'
            f"{card_markup}"
            "</div>"
        ),
        unsafe_allow_html=True,
    )


def render_crop_chips(crops: list[str]) -> None:
    chips = "".join(
        f'<span class="annraksha-chip">{escape(crop)}</span>'
        for crop in crops
    )
    st.markdown(chips, unsafe_allow_html=True)
