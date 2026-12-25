"""Explicit town selection and display of saved case weather context."""
from uuid import uuid4

from components.voice import tr
from tools.weather import WeatherClient, WeatherContext, WeatherError, WeatherLocation

ATTRIBUTION = "[Weather data by Open-Meteo](https://open-meteo.com/) • [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) • [Geocoding data: GeoNames](https://www.geonames.org/)"


def render_town_search(prefix: str, language: str) -> None:
    import streamlit as st

    with st.expander(tr(language, "Optional: add regional weather", "वैकल्पिक: स्थानीय मौसम जोड़ें")):
        st.caption(tr(language,
            "Before filling the case, search a nearby public Indian town or district. No GPS or saved farmer address is used. This sends your town search to Open-Meteo. Do not enter a private address. You can skip weather.",
            "फॉर्म भरने से पहले पास का सार्वजनिक भारतीय शहर या जिला खोजें। GPS या किसान का सहेजा पता उपयोग नहीं होता। खोज Open-Meteo को भेजी जाएगी। निजी पता न लिखें। मौसम छोड़ भी सकते हैं।"))
        with st.form(prefix + "_weather_search", enter_to_submit=False):
            query = st.text_input(tr(language, "Nearby public town / district", "पास का शहर / जिला"),
                                  key=prefix + "_weather_query", max_chars=80)
            search = st.form_submit_button(tr(language, "Search town (Open-Meteo)", "शहर खोजें (Open-Meteo)"))
        if search:
            # Replace prior results even on failure. Never silently use the first city.
            st.session_state[prefix + "_weather_results"] = ()
            st.session_state[prefix + "_weather_generation"] = uuid4().hex
            try:
                with st.spinner(tr(language, "Searching public towns…", "शहर खोज रहे हैं…")):
                    results = WeatherClient().search_locations(query, language)
                st.session_state[prefix + "_weather_results"] = results
                if not results:
                    st.info(tr(language, "No matching Indian town. Try a nearby larger town.",
                                "कोई शहर नहीं मिला। पास का बड़ा शहर खोजें।"))
            except WeatherError:
                st.warning(tr(language, "Town search failed or the name was invalid. You can still investigate without weather.",
                               "शहर की खोज विफल रही या नाम अमान्य था। बिना मौसम जाँच जारी रख सकते हैं।"))
        if st.session_state.get(prefix + "_weather_results"):
            st.info(tr(language, "Choose the correct nearby town in the case form below; weather will be fetched only when you submit.",
                       "नीचे फॉर्म में सही पास का शहर चुनें। मौसम जाँच शुरू करने पर ही लिया जाएगा।"))
        st.caption(ATTRIBUTION)


def select_weather_location(prefix: str, language: str) -> WeatherLocation | None:
    import streamlit as st

    locations = st.session_state.get(prefix + "_weather_results", ())
    if not locations:
        return None
    # Selection is scoped to this case form and search; no implicit default location.
    return st.selectbox(
        tr(language, "Attach regional weather for this field (optional)", "इस खेत के लिए क्षेत्रीय मौसम जोड़ें (वैकल्पिक)"),
        options=[None, *locations],
        format_func=lambda item: tr(language, "Do not attach weather", "मौसम न जोड़ें") if item is None else item.label,
        key=prefix + "_weather_choice_" + st.session_state.get(prefix + "_weather_generation", ""),
        help=tr(language, "Choose a town near the selected field. Only the public town coordinates are sent to Open-Meteo.",
                "चुने खेत के पास का शहर चुनें। केवल सार्वजनिक शहर के निर्देशांक Open-Meteo को भेजे जाते हैं।"),
    )


def render_weather_context(context: WeatherContext, language: str) -> None:
    import streamlit as st

    if context.status == "not_requested":
        st.caption(tr(language, "No external weather was requested for this case.",
                      "इस केस के लिए बाहरी मौसम जानकारी नहीं माँगी गई।"))
        return
    st.subheader(tr(language, "Regional weather context", "क्षेत्रीय मौसम की जानकारी"))
    st.write(context.location.label)
    if context.snapshot is None:
        st.warning(tr(language, "Weather was unavailable during this case. No weather values were inferred.",
                       "इस केस में मौसम उपलब्ध नहीं था। मौसम के मान अनुमान से नहीं भरे गए।"))
        st.caption(ATTRIBUTION)
        return
    snapshot = context.snapshot
    st.caption(tr(language,
        f"Saved case snapshot • Valid: {snapshot.valid_at.isoformat(timespec='minutes')} • Fetched: {snapshot.fetched_at.isoformat(timespec='minutes')}",
        f"सहेजा गया केस मौसम • समय: {snapshot.valid_at.isoformat(timespec='minutes')} • प्राप्त: {snapshot.fetched_at.isoformat(timespec='minutes')}"))
    cols = st.columns(3)
    cols[0].metric(tr(language, "Air temperature", "वायु तापमान"), f"{snapshot.temperature_c:g} °C")
    cols[1].metric(tr(language, "Relative humidity", "सापेक्ष आर्द्रता"), f"{snapshot.humidity_pct:g}%")
    cols[2].metric(tr(language, "Wind (10 m)", "हवा (10 मीटर)"), f"{snapshot.wind_kmh:g} km/h")
    st.caption(tr(language,
        "Daily precipitation includes rain, showers and snow. Recent values are model estimates; today and later are forecasts, not past observations.",
        "दैनिक वर्षण में बारिश और बर्फ शामिल हैं। पिछले दिनों के मान मॉडल अनुमान हैं; आज और आगे के मान पूर्वानुमान हैं।"))
    rows = [{
        tr(language, "Date (IST)", "तारीख (IST)"): item.day.isoformat(),
        tr(language, "Period", "अवधि"): tr(language, "Recent estimate", "पिछला अनुमान") if item.kind == "recent_model_estimate" else tr(language, "Forecast", "पूर्वानुमान"),
        tr(language, "Min temperature (°C)", "न्यूनतम तापमान (°C)"): item.min_temp_c,
        tr(language, "Max temperature (°C)", "अधिकतम तापमान (°C)"): item.max_temp_c,
        tr(language, "Precipitation (mm)", "वर्षण (mm)"): item.precipitation_mm,
    } for item in snapshot.daily]
    st.dataframe(rows, hide_index=True, width="stretch")
    st.info(tr(language, "Regional modeled values are not on-farm measurements or official warnings. They do not confirm disease, water stress, or irrigation requirements.",
               "क्षेत्रीय मॉडल मान खेत की वास्तविक माप या आधिकारिक चेतावनी नहीं हैं। ये रोग, पानी की कमी या सिंचाई आवश्यकता की पुष्टि नहीं करते।"))
    st.caption(ATTRIBUTION)
