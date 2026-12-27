import streamlit as st

from components.layout import render_page_header
from components.report import render_investigation_report
from services.crop_catalog import CROP_LABELS
from services.database import Database


def render() -> None:
    render_page_header(
        "Crop Health Passport",
        "Review investigations for one crop and field across a growing season.",
        eyebrow="Crop history",
    )

    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    fields = database.list_fields(farmer_id)
    if not fields:
        st.info("Create a crop/field record to start a health passport.")
        st.page_link(
            "views/fields.py",
            label="Create crop/field record",
            icon=":material/agriculture:",
        )
        return

    field = st.selectbox(
        "Crop / field",
        options=fields,
        format_func=lambda item: (
            f"{item['name']} — {CROP_LABELS[item['crop']]}"
        ),
    )
    st.write(f"**Crop:** {CROP_LABELS[field['crop']]}")
    st.write(f"**Location:** {field['location'] or 'Not provided'}")
    st.write(
        f"**Season:** {field['season']} • "
        f"{field['growing_season']}"
    )
    st.caption(
        "This timeline does not infer recovery or deterioration from images."
    )
    investigations = database.list_field_investigations(
        farmer_id,
        field["id"],
    )
    if not investigations:
        st.info("No investigations have been saved for this field.")
        return

    comparison_rows = []
    for investigation in investigations:
        report = investigation["report"]
        comparison_rows.append({
            "Date": investigation["created_at"],
            "Problem": investigation["problem_description"],
            "Possible causes": (
                ", ".join(
                    cause.cause
                    for cause in report.possible_causes
                )
                if report
                else "Not available"
            ),
            "Missing information": (
                ", ".join(report.missing_information)
                if report
                else "Not available"
            ),
            "Expert review": (
                "Yes" if report and report.expert_review_required else "No"
            ),
        })

    st.subheader("Investigation comparison")
    st.dataframe(
        comparison_rows,
        hide_index=True,
        width="stretch",
    )

    st.subheader("Investigation timeline")
    for index, investigation in enumerate(investigations, start=1):
        with st.container(border=True, key=f"glass_panel_timeline_{index}"):
            st.write(
                f"**{index}. {investigation['created_at']}** "
                f"— {investigation['status']}"
            )
            st.write(investigation["problem_description"])
            images = database.get_investigation_images(
                farmer_id,
                investigation["id"],
            )
            if images:
                columns = st.columns(min(3, len(images)))
                for image_index, image in enumerate(images):
                    with columns[image_index % len(columns)]:
                        st.image(
                            image["image_data"],
                            caption=image["original_name"],
                            width="stretch",
                        )
            if investigation["report"]:
                render_investigation_report(investigation["report"])


render()
