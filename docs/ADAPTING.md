# Adapting the dashboards for another state or agency

This guide is for a developer at another state or agency who wants to run these dashboards (CVI Traceability,
Infrastructure, Emergency Response) and the two tools for their own state. It lists what to change, in order, and the
rules that live in more than one file. How the pages work is in [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md); read its
sections 1 to 3 first.

## Start here

1. **Ask before reusing.** [`NOTICE`](../NOTICE) says the license is pending WSDA's decision. Until WSDA names a
   license, ask WSDA before you copy or adapt the code.
2. **There is no settings file yet.** Washington and WSDA are written into the code in the places listed below. Change
   them by hand, in the order of the steps, and search for what is left at the end (step 8).
3. **The automated tests are not in this copy.** They stay in WSDA's development repository, and many compare the
   pages with an internal app's own code. Check each step by hand ([`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md),
   section 8).
4. **What you need:** a plain-text editor and Chrome or Edge for the pages; R 4.4 with `sf` to rebuild the map files
   (step 3); Python 3.9 or later and ArcGIS Pro only for the zones tool (step 7).
5. **How long it takes:** the agency's name and look are the quick part. A full adaptation of all three dashboards
   and both tools to another state takes several weeks of developer time, most of it in steps 3, 4 and 6.

Lines are named below by file and by the name of the constant or function, not by line number, since line numbers
change. Search the file for the name.

## Step 1. Decide what you need

| Part | Keep it if |
|---|---|
| CVI Traceability (`site/cvi/`) | You keep a table of certificates of veterinary inspection with origin and destination states and counties (`site/cvi/app/master.js` names the columns, such as `Origin.State`, `Dest.State`, `Origin.County`). |
| Infrastructure (`site/infrastructure/`) | You have facility lists (CSV) to show on a map. |
| Emergency Response (`site/emergency/`) | You track positives of an animal disease emergency. Each emergency is one type file in `site/emergency/types/`. |
| The HPAI table check (`tools/work-pc/`) | You keep an HPAI table laid out like WSDA's and want a quick check in base R. |
| The ArcGIS zones tool (`tools/arcgis-zones/`) | You publish an ArcGIS Online map of HPAI zones from that table. |

## Step 2. The agency's name and look

| What | Where |
|---|---|
| Page titles | `<title>` in `site/index.html`, `site/cvi/index.html`, `site/infrastructure/index.html`, `site/emergency/index.html` |
| Banner title and the logo's alternative text | The `<h1>` and the logo `<img>` near the top of the same four pages |
| Footer: agency name and version | The footer at the bottom of the same four pages; the version as in "Raising the version" ([`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md), section 8) |
| Logo and browser-tab icon | `LOGO` and `FAVICON` in `site/shared/brand.js` (base64 PNGs; the logo's SHA-256 is written beside it) |
| Brand colors | `COLORS` in `site/shared/brand.js` (the pictures) and the `--wsda-*` variables in `site/shared/brand.css` (the pages); the same hex codes repeat in `site/cvi/app/brandedmaps.js`, `site/cvi/app/palettes.js`, `site/shared/facilities.js`, `site/cvi/app/lookup.js` and `site/emergency/branded.js` (`TEAL`, `BLUE`, `GOLD`, `CRIMSON`): search for each hex code |
| Palette names ("WSDA Default", "WSDA Brand", "Single — WSDA Blue" and others) | `site/cvi/app/palettes.js`, and every file that names them (search for `WSDA Default`) |
| Font | Open Sans in `site/shared/brand.css` (`@font-face`, files in `site/shared/fonts/`); the pictures use `FONT` in `site/shared/branded.js`, `site/cvi/app/chartsvg.js` and `site/emergency/chart.js` |
| Source lines on the map pictures ("Data: WSDA Animal Services CVI records", "Source: WSDA CVI") | `site/cvi/app/brandedmaps.js`, `site/infrastructure/branded.js`, `site/emergency/branded.js` |
| Glossary in the footers | `GLOSSARY` in `site/shared/brand.js` |
| Names of the sample and bundle files | `site/shared/guide.js`, `site/shared/sample.js` |
| The Emergency report's header | `site/emergency/report-view.js` (logo, alternative text, title) |
| The saved report text's label | `KIND` in `site/emergency/report-form.js`. It marks the agency's saved files; changing it means older saved files no longer load. |
| The Windows shortcut's icon on a shared drive | `site/shared/wsda.ico` (not used by the pages) |

Internal names such as the `CVIWA` namespace, the view id `'wa'` and the `wsda-` message prefixes in
`site/shared/load.js` are never shown. They can stay.

## Step 3. The state's map files

The pages draw from generated files in `site/geo/`, made by the R scripts in `site/build/`. Each script pins the
SHA-256 of the Census file it reads; a new state needs new pins. Run them from the repository root.

| File | Script | What to change |
|---|---|---|
| `geo/wa-counties.js` (every page) | `derive_counties.R` | The state's FIPS (`STATEFP == "53"`), the county count (`39L`), the output name and its source text |
| `geo/tracts-wa.js`, `geo/places-wa.js`, `geo/citylimits-wa.js` (population layers) | `derive_population.R` | The Census place and tract files and the redistricting file for the state, `STATE_POP_2020` (the total the tracts must add up to), the GEOID prefix, the city limits source (WSDA uses the Washington Department of Revenue's) and the credits |
| `geo/streets-wa.js` (the Streets background) | `derive_streets.R` | It reads Census TIGER roads saved as `.rds` files by WSDA's CVI app (`../CVI_Traceability`, not public); supply the same files for your state |
| `geo/regions/*.js`, `geo/regions/index.js` (neighboring regions) | `derive_regions.R` | `REGIONS` and `SOURCES`: your neighbors, their boxes and the "near" anchor; then `site/geo/regions/index.js` |
| `geo/us-states.js`, `geo/state-centers.js`, `geo/us-insets.js` | `derive_states.R`, `derive_insets.R` | Usually nothing (they cover every state); `derive_states.R` also reads a centers file from the CVI app's folder |

The file names say `wa`; keep them or rename them together with every page that loads them (search for the name).
Rebuilding is described in [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md), "Rebuilding the generated geo files".

## Step 4. The state in the code

| What | Where |
|---|---|
| The opening view and "Fit to Washington" on every map | `WA_VIEW_BOUNDS` in `site/cvi/app/map.js` |
| The map pictures' extent | `WA_LIMITS` in `site/cvi/app/brandedmaps.js` (also used by `site/infrastructure/branded.js`); the fallback box in `site/emergency/branded.js` |
| National Flow's hub | `WA_ANCHOR` in `site/cvi/app/flow.js`; `WA_ANCHOR`, `FLOW_LIMITS` and `STATE_CENTERS` in `site/cvi/app/brandedmaps.js`; the `'WA'` hub in `site/cvi/app/flowmap.js` |
| In-state or not for CVI movements | `isWa` in `site/cvi/app/lookup.js`, `summary.js` and `movement.js`; the `'WA'` tests in `charts.js`, `crossfilter.js`, `focus.js`, `choropleth.js` and `flow.js` (all in `site/cvi/app/`) |
| County land areas ("animals per sq mi") | `LAND_SQ_MI` in `site/cvi/app/choropleth.js`, one entry per county |
| The arrow curves' latitude | `cos(47°)` in `site/cvi/app/movement.js` |
| Emergency: Washington or not | `WA_STATE`, `PLACES`, `OUTSIDE_WA`, `NEAR_KM`, `stateOf`, `placeOf`, `insideWashington` in `site/emergency/rules.js`; see "Rules kept in several copies" |
| Emergency: the box used to spot a swapped or mistyped coordinate | `WA` in `site/emergency/rules.js` |
| Emergency: a zone reaching past the state | `reachesPastWashington` in `site/emergency/rules.js` (Washington's borders written as numbers) |
| Emergency: the people estimate's projection | `PLANE_LAT` in `site/emergency/rules.js` |
| Built-in facility file names (`usda_wa_slaughter_facilities.csv`, `wa_state_*.csv`) | `site/shared/facilities.js` and `site/shared/facility-datasets.js` (two copies; change both) |
| Population layers' file names and city limits credit | `site/shared/population.js` |
| The WSDOT basemap | `site/cvi/app/basemaps.js`, and its host in the CSP of the three dashboards' `index.html` |
| The sample data | `site/cvi/sample.js` and `site/emergency/sample.js` (made-up rows placed in Washington's counties) |

## Step 5. The state's name on screen

The pages write "Washington", "WA", "WA State" and "Outside Washington" in many places: legends, labels, help notes
("?"), messages, the Report view and the map pictures. The main files are `site/emergency/rules.js`, `app.js`,
`report.js`, `report-view.js`, `report-figures.js` and `report-form.js`; `site/cvi/app/ui.js`, `map.js`,
`exports.js`, `summary.js` and `brandedmaps.js`; `site/shared/brand.js` and `facility-details.js`; and the help
notes in the three dashboards' `index.html` (about 50 in the CVI page). Search each file for `Washington` and `WA`
(as a whole word) and read each hit: some are rules (step 4), most are words.

The user guides in `site/emergency/` (`making-the-update.html`, `changing-kinds.html` and their `.txt` twins) and
`site/README.md` describe WSDA's own work and its monthly HPAI update; rewrite them for your agency or remove them.

## Step 6. The emergency types

Each emergency is one file in `site/emergency/types/` (`hpai.js`, and `nws.js`, New World screwworm, as a second example). Adding or
changing one is described in [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md), "Adding an emergency type" and "The kinds of
animal". For another agency, read the whole of `hpai.js`:

- **The columns** of the agency's table, the **statuses** and **closed words**, the **kinds** of animal and their
  words, and the **zone** distances (3 km and 10 km for HPAI).
- **Suggested layers:** the keys of WSDA's facility files; change them to your own.
- **The `report` block** is WSDA's monthly HPAI update: its source line, the status wording ("Washington is ..."),
  links to agr.wa.gov, the hotline and phone numbers, the laboratories' and other agencies' links. Rewrite it, or
  remove the Report view's use of it if you do not make such an update.
- The statuses, zones and suggested layers are marked on the page as examples until the agency confirms them (the
  `EXAMPLES` line in `site/emergency/app.js`); change or remove that line once yours are settled.

The HPAI table check and the zones tool keep their own copies of several of these lists (next section).

## Rules kept in several copies

The two tools run without the pages, so some rules live in more than one file. Change every copy in the same change,
then check the copies give the same results on the same table. WSDA's tests compare most of them; without those
tests, compare by hand.

| Rule | Copies | Compared by WSDA's tests |
|---|---|---|
| Washington or not: the State (68 places outside: the other 49 states, DC, five territories, Canada's 13 provinces and territories), else the County, else the map point | `site/emergency/rules.js` (`PLACES`, `stateOf`, `placeOf`, `coordinateSlip`, `NEAR_KM`); `tools/arcgis-zones/zone_rules.py` (`PLACES`, `OUTSIDE_WA`, `WA_STATE`, `state_of`, `place_of`, `in_washington`, `reaches_washington`, `WA_OUTLINE_TEXT`, `NEAR_EDGE_KM`); `tools/work-pc/check_hpai_table.R` (`PLACES`; a point by the box, as it has no county shapes); the public ArcGIS dashboard's Arcade (kept outside this repository) | Yes, except the Arcade, which is compared only when its file is given |
| The state's outline in the zones tool | `WA_OUTLINE_TEXT` in `zone_rules.py`, made from `site/geo/wa-counties.js` by an R script in WSDA's development repository; make it again when the counties change | Yes |
| The box around the state | `WA` in `rules.js`, `WA_BOX` in `zone_rules.py`, `WA` in `check_hpai_table.R` | The R and the page's |
| The state's counties | `site/geo/wa-counties.js`; `WA_COUNTIES` in `zone_rules.py` and in `check_hpai_table.R`; `LAND_SQ_MI` in `choropleth.js` | The R list and the land areas |
| The HPAI table's columns | `columns` in `types/hpai.js`; `COLUMNS` in `rules.js` and in `zone_rules.py`; `ROLE_NAMES` in `check_hpai_table.R` | Yes (the Python by its results) |
| The counting rules: dates, active or closed on a day, detected after the day left out | `rules.js` (`dateOf`, `readPositives`, `isPast`) and `report.js` (`figures`); `zone_rules.py` (`date_of`, `read_table`, `is_closed`, `build`); `check_hpai_table.R` | Yes, row by row on several dates |
| The kinds of animal and their words | `kinds` and `weak` in `types/hpai.js`; `KINDS`, `WEAK_WORDS` and `ANIMAL_NAMES` in `zone_rules.py`; `KINDS`, `WEAK` and `BLANK_SPECIES` in `check_hpai_table.R`; the public dashboard's Arcade. `layers.bySpecies` in `hpai.js` repeats some bird and cattle words | Yes, except `layers.bySpecies` |
| The statuses and closed words | `statuses` and `closed` in `types/hpai.js`; `CLOSED_WORDS` in `zone_rules.py`; the statuses and closed words in `check_hpai_table.R` | The R and the page's |
| The quarantine words | `QUARANTINE_VALUES` in `site/emergency/types.js`; `QUARANTINE_WORDS` in `zone_rules.py`; `check_hpai_table.R` | Yes |
| The values the public sees (Status, Flock/Herd Type, Quarantine Status) | `PUBLIC_VALUES` in `zone_rules.py`; Backyard and Commercial also in `check_hpai_table.R` and `site/emergency/report-view.js` | The tool's own tests only |
| Columns never read or shown (names, addresses, City) | `PRIVATE` in `rules.js` and in `types.js`; `PRIVATE` and `NEVER_READ` in `zone_rules.py`; `check_hpai_table.R` (`looks_private`) | The R and the page's |
| The zone distances | `zones` in `types/hpai.js`; `INFECTION_KM` and `CONTROL_KM` in `zone_rules.py` (also written in its messages and in `HPAI_Zones.pyt`) | No |
| The version | `VERSION.txt` and the four pages' footers | The release script |

## Step 7. The two tools

**The HPAI table check** (`tools/work-pc/`): change the copies named in the table above, then its wording
("Washington's 39" and others; search `check_hpai_table.R` for `Washington`). `CHECK_HPAI_TABLE.bat` looks for R
through the environment variable `CVI_RSCRIPT` or an R-Portable folder beside it; see its `README.txt`.

**The ArcGIS zones tool** (`tools/arcgis-zones/`): change the copies named above, then:

- `STATEMENT_OPEN` in `zone_rules.py`: the public pop-up's opening words, with WSDA's survey link, phone and web
  address;
- the target names "WSDA HPAI Zones (source)" and "WSDA HPAI Cases (source)" in `zone_rules.py` and `HPAI_Zones.pyt`;
- the field layouts (`CASE_FIELDS`, `ZONE_FIELDS`, `TODAYS_FIELDS`, the last matching WSDA's older layer) if your
  layers differ;
- the public views and filters described in its `README.txt`. The public dashboard itself (its Arcade and elements)
  is built in ArcGIS and is not in this repository.

## Step 8. Check it

1. Search the copy for what is left: `Washington`, `WA` as a whole word, `WSDA`, `agr.wa.gov`, `53` near `STATEFP`,
   and the old hex colors. Read each hit.
2. Follow section 8 of [`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md): open every dashboard over `file://` and over
   `http`, load the sample from the landing page, use each view, and keep the browser's console open (no errors, no
   request to a host the page's CSP does not list).
3. Make a small made-up table for your state (never real data in a test) and compare the Emergency page's figures
   with the HPAI table check's and the zones tool's "Check only" on the same table and date: they must agree.
4. Make each map picture and GIF and look at it: the extent, the source lines, the logo and the colors.

## Things that are easy to miss

- The CSP in each dashboard's `index.html` lists the hosts the basemaps may use. A basemap added or removed means the
  same change there ([`DEVELOPER_GUIDE.md`](DEVELOPER_GUIDE.md), "A new tile basemap").
- Basemaps marked `publish: false` in `site/cvi/app/basemaps.js` and `site/shared/tiles.js` are offered on WSDA's
  pages only. Check each provider's terms for your use; `publicCopy` in `site/shared/release.js` leaves them out
  ("A public copy").
- Each build script pins the exact Census file by its SHA-256; a different vintage or state stops the script until
  the pin is changed.
- The CVI page reads WSDA's master table by its column names (`site/cvi/app/master.js`) and its file name
  (`CVI_Consolidated_Master.csv` in `site/cvi/datasets.js`).
- Changing `KIND` in `site/emergency/report-form.js` stops older saved report texts from loading.
