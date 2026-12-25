"""Optional, bilingual Soil Health Card input and source-specific case display."""
from components.voice import tr
from tools.soil import NUTRIENTS, SOIL_CARD_URL, SOIL_CARD_REFERENCE, SoilSample, india_today

SOURCES = {
    "not_provided": ("No soil information", "मिट्टी की जानकारी उपलब्ध नहीं"),
    "card_transcribed": ("Values copied from a Soil Health Card / lab report", "मृदा स्वास्थ्य कार्ड / लैब रिपोर्ट से लिखे मान"),
    "farmer_reported": ("Farmer-reported / unverified estimate", "किसान द्वारा बताए गए / अपुष्ट मान"),
}
NAMES = {
    "N": ("Nitrogen (N)", "नाइट्रोजन (N)"), "P": ("Phosphorus (P)", "फॉस्फोरस (P)"),
    "K": ("Potassium (K)", "पोटैशियम (K)"), "S": ("Sulphur (S)", "सल्फर (S)"),
    "Zn": ("Zinc (Zn)", "जिंक (Zn)"), "Fe": ("Iron (Fe)", "लोहा (Fe)"),
    "Cu": ("Copper (Cu)", "तांबा (Cu)"), "Mn": ("Manganese (Mn)", "मैंगनीज (Mn)"),
    "B": ("Boron (B)", "बोरॉन (B)"),
}
RATINGS = {
    "very_low": ("Very low", "बहुत कम"), "low": ("Low", "कम"),
    "medium": ("Medium", "मध्यम"), "high": ("High", "अधिक"),
    "very_high": ("Very high", "बहुत अधिक"),
}
TEXTURES = {"sandy": ("Sandy", "बलुई"), "loamy": ("Loamy", "दोमट"),
            "clayey": ("Clayey", "चिकनी"), "silty": ("Silty", "गादयुक्त"),
            "other": ("Other", "अन्य")}
PROPERTIES = {"PH": ("pH", "पीएच"), "EC": ("EC (dS/m)", "ईसी (dS/m)"),
              "OC": ("Organic carbon (%)", "जैविक कार्बन (%)")}


def _label(mapping, key, language):
    return tr(language, *mapping[key])


def _unit_choices(nutrient):
    units = ("kg/ha", "mg/kg", "ppm")
    if nutrient in {"P", "K"}:
        oxide = "P2O5" if nutrient == "P" else "K2O"
        return [(unit, basis) for unit in units for basis in ("not_stated", nutrient, oxide)]
    return [(unit, None) for unit in units]


def _format_unit(choice, language):
    unit, basis = choice
    if basis == "not_stated":
        return f"{unit} ({tr(language, 'basis not stated', 'रासायनिक आधार अज्ञात')})"
    return f"{unit} ({basis})" if basis is not None else unit


def render_soil_inputs(prefix: str, language: str) -> dict:
    import streamlit as st

    key = prefix + "_soil"
    with st.expander(tr(language, "Optional: soil and nutrient information", "वैकल्पिक: मिट्टी और पोषक तत्वों की जानकारी")):
        st.caption(tr(language,
            "Copy only known soil measurements or reported ratings for this plot. Leave unknown values blank. Do not enter farmer/card identifiers, upload a private card, or guess. The app does not authenticate lab reports.",
            "इस खेत के ज्ञात माप या रिपोर्ट की श्रेणी ही लिखें। अज्ञात मान खाली छोड़ें। किसान/कार्ड की निजी जानकारी या अनुमान न दें। ऐप लैब रिपोर्ट का सत्यापन नहीं करता।"))
        source = st.radio(tr(language, "Source of soil information", "मिट्टी की जानकारी का स्रोत"),
                          options=list(SOURCES), format_func=lambda item: _label(SOURCES, item, language),
                          key=key + "_source")
        sample_date = st.date_input(tr(language, "Soil sample date (if known)", "मिट्टी नमूने की तारीख (यदि ज्ञात हो)"),
                                    value=None, max_value=india_today(), key=key + "_date")
        texture = st.selectbox(tr(language, "Soil texture (if known)", "मिट्टी की बनावट (यदि ज्ञात हो)"),
                               options=list(TEXTURES), index=None,
                               format_func=lambda item: _label(TEXTURES, item, language), key=key + "_texture")
        st.markdown(tr(language, "**Soil properties**", "**मिट्टी के गुण**"))
        columns = st.columns(3)
        with columns[0]:
            ph = st.text_input(tr(language, "pH (0–14)", "पीएच (0–14)"), key=key + "_ph", max_chars=24)
        with columns[1]:
            ec = st.text_input(tr(language, "EC (dS/m)", "ईसी (dS/m)"), key=key + "_ec", max_chars=24)
        with columns[2]:
            oc = st.text_input(tr(language, "Organic carbon (%)", "जैविक कार्बन (%)"), key=key + "_oc", max_chars=24)
        st.caption(tr(language, "Use EC only in dS/m and organic carbon only in %. Other units: leave blank rather than convert or guess.",
                      "ईसी केवल dS/m और जैविक कार्बन केवल % में लिखें। अन्य इकाइयों के मान खाली छोड़ें।"))
        st.markdown(tr(language, "**Primary nutrients (N, P, K)**", "**मुख्य पोषक तत्व (N, P, K)**"))
        entries = {}
        for nutrient in NUTRIENTS[:3]:
            entries[nutrient] = _render_nutrient(key, nutrient, language)
        st.caption(f"[{tr(language, 'Official Soil Health Card portal', 'आधिकारिक मृदा स्वास्थ्य कार्ड पोर्टल')}]({SOIL_CARD_URL})")
    with st.expander(tr(language, "Optional: sulphur and micronutrients", "वैकल्पिक: सल्फर और सूक्ष्म पोषक तत्व")):
        st.caption(tr(language, "Same soil source and sample date as above. Enter only reported values or ratings.",
                      "ऊपर के उसी स्रोत और नमूने की तारीख के मान या श्रेणियाँ लिखें।"))
        for nutrient in NUTRIENTS[3:]:
            entries[nutrient] = _render_nutrient(key, nutrient, language)
    return {"source": source, "sample_date": sample_date, "texture": texture,
            "ph": ph, "ec_ds_m": ec, "oc_pct": oc, "nutrients": entries}


def _render_nutrient(key, nutrient, language):
    import streamlit as st

    name = _label(NAMES, nutrient, language)
    cols = st.columns([1.2, 1.3, 1])
    with cols[0]:
        value = st.text_input(f"{name} • {tr(language, 'value', 'मान')}", max_chars=24, key=key + nutrient + "_value")
    with cols[1]:
        unit = st.selectbox(f"{nutrient} • {tr(language, 'reported unit', 'रिपोर्ट की इकाई')}",
                            options=_unit_choices(nutrient), index=None,
                            format_func=lambda item: _format_unit(item, language), key=key + nutrient + "_unit")
    with cols[2]:
        rating = st.selectbox(f"{nutrient} • {tr(language, 'reported rating', 'रिपोर्ट की श्रेणी')}",
                              options=list(RATINGS), index=None,
                              format_func=lambda item: _label(RATINGS, item, language), key=key + nutrient + "_rating")
    return {"value": value, "unit_choice": unit, "rating": rating}


def render_soil_context(sample: SoilSample | None, language: str) -> None:
    import streamlit as st

    st.subheader(tr(language, "Soil and nutrient context", "मिट्टी और पोषक तत्वों की जानकारी"))
    if sample is None:
        st.caption(tr(language, "No structured soil information was supplied.", "मिट्टी की संरचित जानकारी उपलब्ध नहीं थी।"))
        return
    st.write(_label(SOURCES, sample.source, language))
    st.caption(tr(language,
        "User-entered data; not verified by AnnRaksha. Ratings are copied/reported, not calculated by the app.",
        "उपयोगकर्ता द्वारा दिए गए मान; अन्नरक्षा ने उनका सत्यापन नहीं किया। श्रेणियाँ रिपोर्ट से ली गई हैं, ऐप ने नहीं निकालीं।"))
    review = sample.review()
    st.write(tr(language, f"Sample date: {sample.sample_date or 'Unknown'}",
                f"नमूने की तारीख: {sample.sample_date or 'अज्ञात'}"))
    if review["sample_age_days_at_intake"] is not None:
        age = review["sample_age_days_at_intake"]
        st.caption(tr(language, f"Sample age at case intake: {age} days.", f"केस दर्ज करते समय नमूने की उम्र: {age} दिन।"))
    else:
        st.caption(tr(language, "Sample age unknown. Check whether it represents present field conditions.",
                      "नमूने की उम्र अज्ञात है। जाँचें कि यह खेत की वर्तमान स्थिति दर्शाता है या नहीं।"))
    if sample.texture is not None:
        st.write(tr(language, "Reported texture: ", "बताई गई बनावट: ") + _label(TEXTURES, sample.texture, language))
    empty = tr(language, "Not provided", "उपलब्ध नहीं")
    by_name = {item.nutrient: item for item in sample.nutrients}
    parameter_label = tr(language, "Parameter", "मानदंड")
    value_label = tr(language, "Reported value", "बताया गया मान")
    rating_label = tr(language, "Reported rating", "बताई गई श्रेणी")
    rows = []
    for key, value, unit in (("PH", sample.ph, ""), ("EC", sample.ec_ds_m, "dS/m"), ("OC", sample.oc_pct, "%")):
        rows.append({parameter_label: _label(PROPERTIES, key, language),
                     value_label: f"{value:g} {unit}".strip() if value is not None else empty,
                     rating_label: empty})
    for nutrient in NUTRIENTS:
        entry = by_name.get(nutrient)
        value = f"{entry.value:g} {_format_unit((entry.unit, entry.basis), language)}" if entry and entry.value is not None else empty
        rating = _label(RATINGS, entry.reported_rating, language) if entry and entry.reported_rating else empty
        rows.append({parameter_label: _label(NAMES, nutrient, language), value_label: value, rating_label: rating})
    st.dataframe(rows, hide_index=True, width="stretch")
    count = len(review["recorded_parameters"])
    st.caption(tr(language, f"{count}/12 Soil Health Card parameters reported (values or ratings).",
                  f"मृदा स्वास्थ्य कार्ड के {count}/12 मानदंड दिए गए (मान या श्रेणी)।"))
    st.info(tr(language,
        "A reported low/high rating is a clue, not proof of a crop deficiency or excess. No unit conversions or fertilizer doses are calculated.",
        "कम/अधिक श्रेणी एक संकेत है, फसल की कमी या अधिकता का प्रमाण नहीं। इकाई रूपांतरण या खाद की मात्रा नहीं निकाली जाती।"))
    st.caption(f"[{tr(language, 'Soil Health Card parameter reference', 'मृदा स्वास्थ्य कार्ड मानदंड संदर्भ')}]({SOIL_CARD_REFERENCE})")
