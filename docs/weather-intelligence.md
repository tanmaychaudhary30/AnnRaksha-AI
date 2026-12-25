# Regional weather intelligence

AnnRaksha uses Open-Meteo's free non-commercial API for the capstone demo.
No additional API key, payment account, or package is required. The free
service has usage limits and no uptime guarantee. Review the terms and
commercial licensing before any real commercial deployment. Data are credited
to Open-Meteo / CC BY 4.0 and place search to GeoNames.

## Workflow

1. Before filling the investigation form, open **Optional: add regional
   weather**. Enter a nearby public Indian town or district and press
   **Search town (Open-Meteo)**. This deliberately sends only the town query
   to the geocoder, never automatically the saved farmer address or device GPS.
2. In the case form, select the correct nearby town (including its district and
   state) for the selected field. **Do not attach weather** is the default.
3. Submit a valid investigation. On hosted Gemini the existing case consent
   still applies. The supervisor makes one forecast request for the selected
   public town coordinates and attaches the returned weather context to the
   model's text analysis. The model gets regional values/dates, not the town
   name or coordinates from this weather tool.
4. Open **Investigation details → Regional weather context** to see the dated
   saved sample, current temperature, relative humidity and wind, and a six-day
   table (three recent modeled days, today and next two forecast days).
5. Follow-up rounds reuse the original case snapshot (including recorded
   unavailability), not refreshed values. Each saved case retains its own
   snapshot in the existing report JSON without a database migration.

Never enter a private address in the town search. An optional public town is
separate from the field address. The user confirms its approximate relevance;
there is no proof that the plot lies near that town.

## Data contract and uncertainty

- Provider endpoint: Open-Meteo Forecast API, 3 past days + 3 forecast days,
  India local time (IST). Air temperature at 2 m (°C), relative humidity at 2 m
  (%), wind speed at 10 m (km/h); daily min/max temperature and total
  precipitation (mm, includes rain, showers and snowfall).
- Current conditions are modeled regional estimates, not weather-station or
  on-farm readings. Recent past values from the forecast endpoint are modeled
  past weather, not a certified historical observation record. Today and future
  dates are explicitly classified as forecasts. No daily rainfall probability
  or weather warning feed is provided by this revision.
- Fetched time and model-valid time are stored and shown. The response must be
  schema-compatible, from approximately the requested model grid, in expected
  units, physically plausible, complete and recent (within 3 hours, no more
  than 30 minutes ahead). Null or malformed values are rejected, never replaced
  with zero. There is no automatic retry, fallback city or fabricated data.
- Data are contextual, not proof of fungal disease, drought, local rainfall,
  soil moisture, or irrigation requirements. The model is instructed not to
  use forecasts to explain earlier symptoms and not to invent weather values.
  A missing source marker is rejected if weather was not supplied; this is
  a limited guard, not independent verification of all model-generated claims.
  Weather remains separate from farmer statements, image observations and
  numbered agricultural passages. No weather-only claim can promote a
  hypothesis on its own. All reports stay unconfirmed and require expert review.
- Weather availability is optional; invalid input, missing selection, or
  provider errors do not stop otherwise valid investigations. A failed lookup
  is explicitly recorded; prior reports remain valid on application updates.
- The geocoding action and forecast each make at most one external request,
  with an 8-second network-phase timeout; no periodic refresh. Hosting IPs
  may share the provider's rate limit.

## Verification

Automated tests use fixtures and mock HTTP only. They verify provider contracts,
unit/range/date validation, public India-only geocoding, no automatic selection,
optional failure, snapshot reuse, separate provenance and database round trip.

Run full regression:
```powershell
python -B -m unittest discover -s tests -v
```

Optional live provider check (no credentials or personal data):
```powershell
python -B -m scripts.smoke_weather --town Mathura --region "Uttar Pradesh"
```

For the live deployed workflow, select a public nearby demo town, submit a
non-sensitive sample crop case, check the weather details and verify that
follow-up keeps the displayed fetched time unchanged. Repeat without selecting
weather. The user completed the live provider smoke on 25 Dec 2026 (geocoding first returned ambiguous matches, then a district-qualified query successfully retrieved and validated all six days). Deployed UI and integrated case verification still require testing.

Official resources: [forecast documentation](https://open-meteo.com/en/docs),
[geocoding](https://open-meteo.com/en/docs/geocoding-api),
[terms](https://open-meteo.com/en/terms),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
