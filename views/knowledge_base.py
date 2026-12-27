import streamlit as st

from components.layout import render_page_header, render_status_chip
from services.crop_catalog import CROP_LABELS
from services.knowledge_base import (
    load_crop_coverage,
    load_source_registry,
    rag_profile,
)


def _display_registry() -> None:
    registry = load_source_registry()
    crop_filter = st.selectbox(
        "Filter source registry by crop",
        options=["All crops", *CROP_LABELS.values()],
        key="knowledge_crop_filter",
    )

    if crop_filter != "All crops":
        value = next(
            key for key, label in CROP_LABELS.items() if label == crop_filter
        )
        registry = [row for row in registry if row.get("crop") == value]

    display_rows = []
    for row in registry:
        display_rows.append({
            "Document ID": row.get("document_id", ""),
            "Crop": CROP_LABELS.get(row.get("crop", ""), row.get("crop", "")),
            "Document title": (
                row.get("document_title") or "Metadata pending"
            ),
            "Publisher": row.get("publisher") or "Metadata pending",
            "Review status": row.get("review_status") or "Metadata pending",
            "License status": row.get("license_status") or "Metadata pending",
            "Local file": row.get("local_file", ""),
            "Source URL": row.get("source_url", ""),
        })

    for index, row in enumerate(display_rows):
        with st.container(border=True, key=f"glass_panel_source_{index}"):
            top_left, top_right = st.columns([3, 1])
            with top_left:
                st.subheader(row["Document title"])
                st.caption(f"{row['Document ID']} • {row['Crop']}")
            with top_right:
                status = row["Review status"]
                tone = "success" if status == "inspected" else "warning"
                render_status_chip(status.replace("_", " ").title(), tone=tone)

            st.write(f"**Publisher:** {row['Publisher']}")
            st.write(f"**License:** {row['License status']}")
            st.caption(f"Local file: {row['Local file']}")
            if rag_profile() == "cloud_demo":
                st.link_button("Read original source", row["Source URL"])

    st.caption(
        "Incomplete metadata remains marked as pending. "
        "No missing title, publisher or URL has been invented."
    )


def _display_coverage() -> None:
    st.subheader("Crop coverage matrix")
    coverage = load_crop_coverage()
    columns = st.columns(2)
    for index, row in enumerate(coverage):
        with columns[index % 2]:
            with st.container(border=True, key=f"glass_panel_coverage_{index}"):
                crop = CROP_LABELS.get(
                    row.get("crop", ""),
                    row.get("crop", ""),
                )
                st.subheader(crop)
                st.write(
                    "**Disease / pest names:** "
                    f"{row.get('disease_pest_names', '')}"
                )
                st.write(
                    "**Diagnostic symptoms:** "
                    f"{row.get('diagnostic_symptoms', '')}"
                )
                st.write(
                    "**Causal organisms:** "
                    f"{row.get('causal_organisms', '')}"
                )
                st.write(
                    "**Favourable conditions:** "
                    f"{row.get('favourable_conditions', '')}"
                )
                st.write(
                    "**Monitoring / ETL:** "
                    f"{row.get('monitoring_etl', '')}"
                )
                st.write(
                    "**Management:** "
                    f"{row.get('management', '')}"
                )
                st.write(
                    "**Main gap:** "
                    f"{row.get('main_gap', '')}"
                )


def render() -> None:
    render_page_header(
        "Knowledge Base",
        "Browse the existing source registry and crop coverage matrix. "
        "All records are read-only and preserve current metadata status.",
        eyebrow="Agricultural evidence",
    )

    st.subheader("Six crop categories")
    crop_columns = st.columns(3)
    for index, label in enumerate(CROP_LABELS.values()):
        with crop_columns[index % 3]:
            st.markdown(
                f'<span class="annraksha-chip">{label}</span>',
                unsafe_allow_html=True,
            )

    st.subheader("Source registry")
    st.caption(
        "Verified, pending and unverified statuses are shown exactly as "
        "recorded in the local registry."
    )
    _display_registry()

    if rag_profile() == "cloud_demo":
        st.info("Cloud demo: a small set of original, source-linked diagnostic notes covers six crops. This is not the complete local corpus; expert review and wider coverage are pending.")
    else:
        _display_coverage()


render()
