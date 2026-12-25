# Soil and nutrient intelligence

This optional module supports the twelve parameters described by India's
Department of Agriculture & Farmers Welfare [Soil Health Card FAQ](https://soilhealth.dac.gov.in/files/FAQ_Final_English.pdf)
and [2025 scheme overview](https://www.pib.gov.in/PressNoteDetails.aspx?ModuleId=3&NoteId=153741&lang=1&reg=3).
The government sources explain the scope of the inputs; neither source
authenticates the data entered into AnnRaksha.

## Data entry

Under New Investigation, open **Optional: soil and nutrient information**.
Choose a source:

- **No soil information**: leave all fields blank to continue without structured soil context.
- **Values copied from a Soil Health Card / lab report**: manually transcribe
  only known measurements or ratings from the relevant plot's sample.
  AnnRaksha does not authenticate the original document.
- **Farmer-reported / unverified estimate**: explicitly label farmer estimates;
  do not fill missing numbers by guessing.

Record the sample date when known (not today's date unless collected today)
and soil texture when known. Enter pH (0–14), EC in dS/m, organic carbon in
percent, and available N, P and K. The separate optional S and micronutrient
expander supports S, Zn, Fe, Cu, Mn and B. For each nutrient, enter its numeric
value and original unit (kg/ha, mg/kg or ppm); a reported rating can be entered
without a numeric value. Select the reported chemical basis for P/P2O5 or
K/K2O, or **basis not stated** if unspecified. No conversion is performed,
even between commonly related units. Enter measurements only in supported
units; leave other values blank. Leave "not detected", "<x", uncertain and
missing readings blank rather than assigning them zero.

The date must not be after the intake date. Empty, negative, non-finite,
out-of-range, duplicate, or incompletely specified numeric readings are
rejected as appropriate. A genuine zero remains zero. Choose the source
before submitting soil details; the case will not submit with invalid soil
data. No lookup of card IDs, names, Aadhaar, phone numbers, addresses or
private soil records is performed. Hosted demos accept only non-sensitive
sample values, sent with the ordinary consent-protected investigation context.

## Investigation workflow and evidence boundaries

- The supervisor receives an immutable validated sample with source and
  sample date, calculates the age at intake when known, and enumerates supplied
  and missing parameters. It preserves explicitly reported low/high ratings,
  not inferred diagnostic thresholds.
- The Soil Tool passes the structured sample and deterministic review summary
  to the existing text-model investigation. The raw sample and calculated
  completeness review are separate from farmer descriptions, image observations,
  Open-Meteo weather data and numbered agricultural passages. No additional
  model call or external soil request is made.
- The Investigation Agent considers compatible nutrient and soil stress
  hypotheses, management, image symptoms and relevant agricultural evidence.
  Soil-only hypotheses remain weak in the absence of traceable agricultural
  support. No universal crop-specific threshold, nutrient score, recommended
  fertilizer dose, or pH/EC treatment prescription is calculated.
- The Validation Agent removes soil-marked claims for unsupplied parameters
  and numerical soil-marked free-text claims. The true entered readings
  appear in the separate backend-owned source table. This marker guard does
  not independently verify all generated interpretations or unmarked claims.
  An old/unknown date, unknown method or ambiguous chemical basis is not
  proof of a crop problem. All hypotheses stay unconfirmed.
- Open **Investigation details → Soil and nutrient context** to see the
  sample source, date, optional texture, twelve parameter rows, missing
  values and reported ratings. It is persisted in the existing report JSON
  and reused during the case's follow-ups. No database migration is required.

## Government data

The official [Soil Health Card portal](https://soilhealth.dac.gov.in/) is
linked for the user to obtain their own report through authorized means.
Government sources describe regional soil fertility maps (see [PIB's SLUSI
release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2110419&lang=2&noshow=1&reg=48)).
No public, unauthenticated plot-specific Soil Health Card API or dependable
data.gov.in soil nutrient endpoint was established during this implementation.
Accordingly, no portal credentials, scraping, speculative API resource IDs,
or regional averages substituted for field samples are included. A future
government-data integration must verify a specific dataset, licensing, geography,
measurement methods, date and access limits, then label it regional context
rather than an individual lab result.

## Verification

The tests use synthetic soil samples and simulated inference, not live lab
results. Run the full regression suite:

```powershell
python -B -m unittest discover -s tests -v
```

Live demonstration (sample only, not a real lab result): select a manually
transcribed sample source, provide pH 7.2, EC 0.65 dS/m, OC 0.40%, N
220 kg/ha with a *sample reported* low rating, and leave other values blank.
Verify the source table, missing parameters, cautious interpretation, and
unchanged soil readings on follow-up. Then submit without soil data and
verify that no values appear. The sample ratings are illustrative entries,
not independently determined classifications. Live deployed testing and
expert review are still required.
