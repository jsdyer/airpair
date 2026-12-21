# Air Pair

[Open Air Pair](https://coolcode.ca/airpair/) to check Canadian air quality reports and hourly forecasts for one or two locations. Use PM2.5 history to compare fine particle concentrations from two provincial monitoring stations with model estimates in µg/m³. The original station comparison runs from a dated snapshot. The smoke calendar also covers monitors across Canada. Optional worldwide forecasts and unsaved wind lookups call Open-Meteo directly.

<!-- coolcode:guide -->
Try Halifax beside Halifax Downtown. Select **Check AQHI**, check the time on each report and open the hourly forecast to see when a higher reading is expected. Share the two places with a friend using **Link to selection**. They can check for fresh numbers. Canadian AQHI, U.S. AQI and measured PM2.5 use different scales. For a historical example, compare Lake Major on May 29 and 30, 2023 in the smoke calendar.
<!-- /coolcode:guide -->

## Canadian AQHI

[Halifax and Halifax Downtown](https://coolcode.ca/airpair/#aqhi=CBUCG,CAPHL) · [Toronto and Toronto Downtown](https://coolcode.ca/airpair/#aqhi=FEUZB,FCWYG) · [Metro Vancouver NW and SE](https://coolcode.ca/airpair/#aqhi=JBRIK,JAZBU) · [Winnipeg](https://coolcode.ca/airpair/#aqhi=GBEIN)

The place list comes from [Environment and Climate Change Canada’s GeoMet directory](https://api.weather.gc.ca/collections/aqhi-stations?f=html). Selecting **Check AQHI** sends each public place code to GeoMet to request its [observations](https://open.canada.ca/data/en/dataset/28936e1b-681f-4c73-b04a-e86d4b3917c6) and [forecasts](https://open.canada.ca/data/en/dataset/a563e47d-6eb9-4f7f-933c-222ae49fe57f). No account, address or browser geolocation is needed. The link stores the chosen area codes in the URL fragment. Responses stay in the tab. Refresh the reports manually.

Reports marked latest are rounded to the nearest level on the Canadian 1 to 10+ scale. The original decimal value and local observation time appear beside the level. After three hours we flag an older report. We use one forecast issue up to 18 hours old and show the next 12 hourly times, with missing or conflicting values left blank. The displayed high uses only those available hours. These age limits are site display choices. Times use the agency’s local labels where supplied, with UTC for the issue time and as a fallback. For public guidance see [Canada’s official reports](https://weather.gc.ca/airquality/pages/index_e.html).

The 134-location list was downloaded on December 21, 2026. Run `python3 scripts/aqhi_places.py /tmp/new-aqhi.json` to prepare a replacement, compare names and IDs with `web/data/aqhi-places.json`, review example links, then replace the directory and update this date. Builds remain offline. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).

## AirNow in Washington

[Find the reporting area for a Washington destination](https://coolcode.ca/airpair/airnow/). Enter a five-digit ZIP code or choose a suggested stop. For example, the December 19, 2026 directory maps Blaine (98230) and Lynden (98264) to Bellingham. The membership list counts ZIP assignments, never stations. A missing ZIP means there’s no match in the saved Washington list. [AirNow](https://www.airnow.gov/) may still find nearby monitors.

Credit to federal, state, local and tribal air quality agencies and the U.S. EPA AirNow program. [Partners](https://www.airnow.gov/partners/) · [ZIP directory](https://files.airnowtech.org/airnow/today/cityzipcodes.csv) · [AirNow reporting areas](https://docs.airnowapi.org/faq) · [AirNow Data Exchange Guidelines](https://docs.airnowapi.org/docs/DataUseGuidelines.pdf). Air Pair stores only ZIP codes, reporting-area names, counts and check metadata for this lookup. The official area link passes the published name, state and country. A visitor’s ZIP entry stays on their device. No location permission is needed. AirNow observations are preliminary. Use the official site for current values, forecasts and advisories. Before adding observations, review agency notification, currency, attribution and unmodified display requirements.

Compare the [U.S. AQI](https://www.airnow.gov/aqi/aqi-basics/) with [Canada’s AQHI](https://www.canada.ca/en/environment-climate-change/services/air-quality-health-index/about.html) and the last available hourly PM2.5 measurement in the saved Langley Central week. The latter is preliminary, labelled in UTC, from Metro Vancouver via the Province of British Columbia (see attribution below). These are different scales and time windows. Air Pair never subtracts or ranks them.

Set `AIRNOW_API_KEY` in GitHub Actions repository secrets. On main pushes, scheduled runs (11:32 UTC daily) and manual Pages refreshes, `scripts/airnow.py` fetches the pipe-delimited daily directory and makes one authenticated [Current Observations by ZIP](https://docs.airnowapi.org/webservices/) request for Bellingham 98225 using the current `/aq/observation/current/ziplatlong/` endpoint. It checks the returned reporting-area name against the directory, discards the response and keeps only the check result. This one example cannot establish the availability of observations elsewhere. There are no API calls per visitor.

The [saved edition](https://coolcode.ca/airpair/data/airnow.json) gives separate directory and API results. Duplicate ZIPs, invalid labels, missing reference ZIPs and a drop exceeding 10% from the prior edition stop a directory replacement. The previous map remains available with a warning. A failed key check does not block a good public file. The [health file](https://coolcode.ca/airpair/api-health.json) retains independent AirNow and Taiwan receipts. The workflow flags either AirNow failure after publishing the status. Recheck with a manual Pages run after correcting access. Review the `stops` list in `web/airnow/model.mjs` to change the example destinations. All Washington assignments are available regardless of the buttons.

## Taiwan and Langley

[Compare the same 72 UTC labels in Taiwan and British Columbia](https://coolcode.ca/airpair/taiwan/). The daily comparison uses the last three complete UTC dates in Air Pair’s Langley Central week, instrument `PM25_T640`. Metro Vancouver observations via the Province of British Columbia are preliminary. See the provincial attribution below.

Taiwan’s Ministry of Environment, [Air quality index (AQI)(historical data), AQX_P_488](https://data.moenv.gov.tw/en/dataset/detail/AQX_P_488), 2026 onward. The page and JSON give the retrieval date. Data are available to the public under the [Open Government Data License, version 1.0](https://data.gov.tw/en/license), subject to its terms. The collector selects Zhongshan (Taipei), Hualien and Zuoying (Kaohsiung), verifies the county and preserves the original station ID. It uses [hourly fine particles](https://airtw.moenv.gov.tw/) in µg/m³ and excludes the AQI and moving average fields. Taiwan’s DataCreationDate is treated as a local hour label (UTC+8). B.C. supplies fixed PST (UTC−8). Collection and averaging intervals may differ. Each match means two published labels align after conversion, with no claim of identical sampling intervals or citywide conditions. Missing, flagged, nonnumeric, conflicting, negative and implausibly high values above 2,000 are gaps. A numeric zero counts.

The main-branch daily job at 11:32 UTC and manual Pages refresh use the Actions secret `MOENV_API_KEY` only in `scripts/taiwan.py`. Three filtered requests use the [official API](https://data.moenv.gov.tw/en/paradigm), with bounded retries and no redirects. A check requires a recent BC window and at least 18 matched hours at one station. On failure the script preserves the previous `web/data/taiwan.json`, writes a safe `web/api-health.json` receipt and flags the workflow. The receipt distinguishes missing credentials, rejected access, quota, upstream availability and invalid data. The visitor's browser loads a local snapshot and makes no MOENV requests.

## Smoke calendar

[Start at Lake Major in Nova Scotia](https://coolcode.ca/airpair/#smoke=030120,2023-05-30,100) or [see Kelowna in August 2023](https://coolcode.ca/airpair/#smoke=100703,2023-08-20,50). Choose a year, province, monitor, radius and day. The calendar displays the measured mean and marks days with nearby heat detections. The compass compares the closest detection with the midday wind at the monitor. The same monitor can be compared across available years. “Highest day” uses the earliest maximum of the displayed means for the selected station and year.

- **Fine particles.** Environment and Climate Change Canada, [National Air Pollution Surveillance Program](https://open.canada.ca/data/en/dataset/1b36a356-defd-4813-acea-47bc3abd859b), accessed 2026. Available from the Government of Canada Open Data Portal at open.canada.ca. The [hourly files](https://data-donnees.az.ec.gc.ca/data/air/monitor/national-air-pollution-surveillance-naps-program/Data-Donnees?lang=en) give 24 hourly averages by local standard day. The calendar chooses the method with the most numeric readings across the year for each ID (first appearing wins ties). Methods may differ between years. Station availability varies. Valid zeroes count, missing values and −999 do not. Means require 18 hours and are rounded to one decimal place. Colour bands are descriptive. Source precision and methods can differ from the provincial comparisons.
- **Heat.** Natural Resources Canada [Fire M3 satellite archive](https://cwfis.cfs.nrcan.gc.ca/downloads/hotspots/archive/). Archived UTC detection times are converted to station standard days. The 25, 50 and 100 km radii use great-circle distance to the monitor. Repeated detections count separately. The closest detection lists its sensor, coordinates and UTC time. A question mark flags local days overlapping a UTC date absent from the annual archive, including December 31. Cloud, industrial heat, missed passes and long-range transport limit interpretation on all dates. No smoke origin is inferred. These two datasets contain information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada).
- **Wind.** Contains modified Copernicus Climate Change Service information. [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) provides ERA5 wind from the nearest hour to 12 noon station standard time, ties later. It is a grid estimate at 10 m, distinct from measured PM2.5 and from the wind at plume height. A bearing is where the wind comes from. The arrow runs from that bearing toward the monitor.
- **Privacy.** Four examples have saved winds. Elsewhere choose **Load winds for this month** to send the selected public monitor coordinates and period directly to Open-Meteo. No personal coordinates, postal code or uploaded data are sent. This result is reused in the current tab. Calendar dates and monitor IDs are in the link fragment. The archive downloads no other external data in the visitor's browser.

### Archive refresh

The existing daily job checks for the next common annual edition on the first of each month. An unpublished annual file (404) leaves prior editions in place. The checked 2023 and 2024 records need no keys. For a repeat import run `python3 scripts/refresh_calendar.py 2024` with the year required. This uses the ECCC data catalogue file endpoint, NRCan annual CSV ZIP and Open-Meteo Historical Weather. A temporary cache is cleared afterwards. A local scratch directory can be supplied as a second argument for a reviewed year, with files named `pm2024`, `2024.zip` and `wind<ID>.json` for the same station coordinates and dates. Start with a fresh directory per year when downloading. Review station offsets in `scripts/calendar_archive.py`, especially time-zone boundaries. Update `EXAMPLES` in `scripts/refresh_calendar.py` to bundle additional wind records. The UI automatically lists all available NAPS monitors with data. Example links in `web/index.html` use `#smoke=NAPS_ID,YYYY-MM-DD,RADIUS`. Run the tests below and commit the validated files in `web/data/smoke` with any code changes. Push main to publish. Neither the raw archives nor temporary intermediate files belong in Git.


[Explore the measured Lake Major peak](https://coolcode.ca/airpair/?station=lake-major&start=2023-05-27).

## Station data

| Monitor | Source and instrument | Time and coverage |
| --- | --- | --- |
| Langley Central, BC (E209178) | Metro Vancouver station in the [B.C. PM2.5 hourly feed](https://www.env.gov.bc.ca/epd/bcairquality/aqo/csv/Hourly_Raw_Air_Data/Air_Quality/PM25.csv). Uses the reported concentration, instrument and coordinates in the file. | The source labels time as PST (fixed UTC−8). The dashboard selects the last seven complete UTC dates in the rolling feed. Preliminary data can change. |
| Lake Major, NS (NAPS 030120) | [Nova Scotia’s validated annual PM2.5 file](https://data.novascotia.ca/datasets/de89-3xrj). The BAM and T640 series are preserved separately whenever they occur in a displayed window. The model request uses the station position rounded to 44.72° N, 63.48° W. | [Nova Scotia reports AST](https://novascotia.ca/nse/airdata/DataValidationTable.html) year-round (UTC−4). The most recent seven complete UTC dates in the file and May 27–June 2, 2023 are available. An end-of-day Dec 31 hour may fall on Jan 1 UTC. |

The exact provincial files and each CAMS query are linked from the dashboard. Lake Major uses the [full public SODA3 CSV export](https://data.novascotia.ca/api/v3/views/de89-3xrj/export.csv), which needs no API key and replaces the retired `rows.csv` download. The refresh checks the release date, headers, row count and number of populated cells per column against [provincial metadata](https://data.novascotia.ca/api/views/de89-3xrj.json). It counts repeated measurements before grouping by instrument and hour. An incomplete file stops the refresh. The [provincial network map](https://novascotia.ca/nse/air/docs/AirMonitoringNetworkMap.pdf) identifies the Lake Major monitor. [Station coordinates are published in Table 9](https://dalspaceb.library.dal.ca/server/api/core/bitstreams/9a1b09aa-4a70-4fd0-8fdb-c23e4f89e0b6/content). Nova Scotia applied a T640 mass-alignment adjustment to data collected from January 2, 2024. The source release already includes that treatment.

## How the comparison works

UTC is the join key. Station hours use the fixed source offsets even during summer. The point estimate at the label time is compared to a measured hourly average. National monitoring data follow an [hour-ending convention](https://www.canada.ca/en/environment-climate-change/services/environmental-indicators/air-quality.html). This comparison retains source label times. A model timestamp and an averaged sample can represent different spatial and temporal scales.

At Lake Major on May 30, 2023 at 23:00 UTC, the T640 reached its highest paired concentration of 71.2 µg/m³. CAMS estimated 85.4 µg/m³ at that hour and reached 121.5 µg/m³ one hour later. The comparison levels (5, 10, 25 and 50 µg/m³) let the reader count both-above, monitor-only and model-only hours. Each series must meet or exceed the selected value to count. These are exploratory hourly cutoffs. Both providers use the same paired-hour rules and daily UTC groups.

Each 7-day window has 168 expected UTC timestamps. Missing, nonnumeric and conflicting duplicate readings remain missing. Repeated identical records are counted once within an instrument. Parallel instruments remain individually selectable. Both peaks use only paired hours, and ties select the earliest UTC hour. Mean difference is the average of model minus monitor. Mean absolute error averages the absolute differences. The station-hour count in the catalogue counts an hour once if any instrument and CAMS have a numeric value. It does not add OpenWeather hours to CAMS coverage. An observed concentration cannot identify a pollution source.

* **CAMS Global via Open-Meteo.** [Archived atmospheric composition forecast output](https://open-meteo.com/en/docs/air-quality-api) is available globally from August 2022. Native resolution is about 45 km and three hours. Open-Meteo supplies interpolated hourly concentrations. The browser shows exact input coordinates, the grid point returned, hourly values and paired errors for this provider.
* **OpenWeather.** The [historical Air Pollution API](https://openweathermap.org/api/air-pollution) returns hourly PM2.5 concentration in µg/m³. The refresh can compute daily and weekly counts, bias, mean absolute error, and paired peak times from those individual values. The snapshot stores the hourly model-minus-monitor difference where both inputs exist and derived period statistics. The chart reconstructs each paired model value from the monitor and that difference. OpenWeather has its own model selector and reports its availability for each window. Hourly CAMS data never fill a missing OpenWeather result.

## Refresh, testing and deployment

The repository includes an offline comparison edition. CI runs on pull requests and pushes. The main-branch workflow checks sources daily at 11:32 UTC and on manual dispatch. A successful refresh commits the data to preserve the last edition and deploys the checked static build. Failed station or CAMS downloads leave the previous snapshot intact. If the optional OpenWeather source fails, its period reports unavailable and the public CAMS comparison can still refresh. Earlier editions remain in Git history. The site shows its retrieval time and the newest station timestamp present in the feed. Public-repository schedules depend on GitHub Actions remaining enabled.

To activate the optional OpenWeather channel, use a newly provisioned key stored in this repository’s GitHub Actions secret named `COOLCODE_OPENWEATHER_API_KEY`. The credential is scoped to the trusted main-branch refresh step. With the secret unset, the daily refresh uses public data only. The free plan includes the air pollution endpoint. Each refresh makes three weekly OpenWeather queries and three keyless CAMS queries. Credentials are never requested by the web page or written to the snapshot.

```sh
python3 scripts/refresh.py     # optional; keyless public feeds by default
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m http.server --directory dist
```

The optional local browser smoke test uses Playwright and Chromium. Install `tests/browser-requirements.txt` and Chromium, then run `python3 tests/browser_smoke.py`. A preinstalled browser can be selected with `TEST_CHROMIUM`.

## Data credits

* Langley observations from Metro Vancouver, distributed by the Province of British Columbia. The [provincial station page](https://www.env.gov.bc.ca/epd/bcairquality/data/station.html?id=E209178) identifies its [Open Government Licence – British Columbia](https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc). Lake Major observations contain information licensed under the [Open Government Licence – Nova Scotia](https://novascotia.ca/opendata/licence.asp).
* Contains modified Copernicus Atmosphere Monitoring Service information delivered by [Open-Meteo](https://open-meteo.com/en/docs/air-quality-api), provided under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Air Pair converts labels to UTC, aligns source series and calculates differences. The Canadian series uses [ECMWF’s CAMS Global forecast](https://www.ecmwf.int/en/forecasts/datasets/cams-global-atmospheric-composition-forecasts). Open-Meteo also credits the [CAMS ENSEMBLE providers of its European regional service](https://confluence.ecmwf.int/spaces/CKB/pages/202173092/CAMS+Regional+European+air+quality+analysis+and+forecast+data+documentation). The keyless Open-Meteo service is for [non-commercial use](https://open-meteo.com/en/terms).
* Optional OpenWeather results are powered by [OpenWeather](https://openweathermap.org/). The OpenWeather-derived database of hourly differences and period statistics in `windows[].openweather` is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Its published contents are available under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See the [self-service licensing guide](https://openweathermap.org/guide) and [pricing and licence table](https://openweathermap.org/full-price). The OpenWeather logo is used for attribution under its [brand guidelines](https://openweather.co.uk/brand_guidelines). Original third-party source data retain their respective licences.


## Added browser workflow

Compare the saved Langley and Lake Major monitor readings with model estimates, then use the broader comparison to explore six pollutants at any two coordinates. Worldwide values are CAMS Global model forecasts. Alternatively, compare two hourly observation CSV files locally, retaining missing hours and calculating differences only where both values exist.

Local CSV format: `time,value`, followed by hourly ISO timestamps with an explicit UTC offset and concentrations in µg/m³. Use the same pollutant and units in both files; blanks remain missing. Maximum 10,000 readings and 2 MB per file. Global requests are opt-in, cached in the current tab and attributed to CAMS / Open-Meteo.

<!-- schedule-reliability -->
## Schedule reliability

Public GitHub repositories can have scheduled workflows disabled after 60 days of inactivity. A separate weekly [schedule guard](.github/workflows/schedule-guard.yml) calls GitHub's enable-workflow API for an explicit list of refresh workflows and itself. It can restore workflows disabled for inactivity, preserves manually disabled workflows, and runs independently of collection failures.

This is an interim mitigation, not a scheduling guarantee: GitHub does not document active-workflow renewal as a permanent exemption, and scheduled runs can be delayed or dropped. A scheduler on our own Linux server is the planned independent trigger. The guard does not collect data, create dummy commits, or change source/check timestamps; successful collection and published data freshness still need monitoring.
<!-- /schedule-reliability -->

### Read a paired hour

Tap the plot or use the arrow keys on the hour slider to compare a measurement and model estimate at the same time. Both station time and UTC are shown. The two peak shortcuts use the existing matched hours only. Jump to the corresponding table row to see its values. Missing observations remain gaps.
