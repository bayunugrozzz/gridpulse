# GridPulse
## Phase 1 — Source Exploration & Data Feasibility

### 1. Project Overview

GridPulse adalah platform data engineering ringan untuk mengintegrasikan data kelistrikan dan cuaca guna mendukung analisis energi dan iklim.

Platform menggunakan dua sumber data utama:

- Open-Meteo Historical Weather API
- Ember Monthly Electricity Data API

Data akan diproses menggunakan arsitektur Bronze, Silver, dan Gold, dengan Parquet sebagai format penyimpanan utama serta DuckDB dan dbt untuk analitik.

### 2. Final Geographic Scope

MVP menggunakan empat negara:

| Country | Entity Code | Weather Location | Timezone |
|---|---|---|---|
| Thailand | THA | Bangkok | Asia/Bangkok |
| Philippines | PHL | Manila | Asia/Manila |
| Australia | AUS | Sydney | Australia/Sydney |
| Germany | DEU | Berlin | Europe/Berlin |

Koordinat yang digunakan dalam konfigurasi:

| Location | Latitude | Longitude |
|---|---:|---:|
| Bangkok | 13.7563 | 100.5018 |
| Manila | 14.5995 | 120.9842 |
| Sydney | -33.8688 | 151.2093 |
| Berlin | 52.5200 | 13.4050 |

Koordinat aktual hasil resolusi grid Open-Meteo dan elevation harus disimpan sebagai metadata, terpisah dari koordinat konfigurasi.

### 3. Historical Period

Seluruh dataset MVP menggunakan periode:

- Start date: 2023-01-01
- End date: 2025-12-31

Granularitas:
- Weather: Daily
- Electricity: Monthly

### 4. Data Sources

#### 4.1 Open-Meteo Historical Weather API

Endpoint:

`https://archive-api.open-meteo.com/v1/archive`

Dataset: `weather_daily`

Variables:

| Variable | Unit | Description |
|---|---|---|
| temperature_2m_mean | °C | Daily mean temperature |
| temperature_2m_max | °C | Daily maximum temperature |
| temperature_2m_min | °C | Daily minimum temperature |
| relative_humidity_2m_mean | % | Daily mean relative humidity |
| precipitation_sum | mm | Daily precipitation |
| wind_speed_10m_max | km/h | Daily maximum wind speed |
| shortwave_radiation_sum | MJ/m² | Daily shortwave radiation |
| weather_code | WMO code | Daily weather condition |

Natural key:

`(location_id, observation_date)`

Expected volume:

4 locations × 1,096 days = **4,384 records**.

Validation results:
- All locations returned HTTP 200.
- All locations have 1,096 records.
- No missing dates.
- No duplicate dates.
- No null values.
- All eight variables are available.
- All units match the expected specifications.
- Returned timezone matches the requested IANA timezone.

Important implementation notes:
- Store IANA timezone identifiers.
- Preserve requested and returned coordinates separately.
- Treat `weather_code` as categorical data, not a continuous numerical metric.
- Do not calculate averages of WMO weather codes.

#### 4.2 Ember Monthly Electricity API

API base:

`https://api.ember-energy.org/v1`

Datasets:

1. `electricity-generation`
2. `power-sector-emissions`
3. `carbon-intensity`
4. `electricity-demand`

Granularity: Monthly.

Expected coverage: 36 months per country.

Expected records:

| Dataset | Thailand | Philippines | Australia | Germany | Total |
|---|---:|---:|---:|---:|---:|
| Electricity generation | 288 | 288 | 252 | 360 | 1,188 |
| Power-sector emissions | 288 | 288 | 252 | 360 | 1,188 |
| Carbon intensity | 36 | 36 | 36 | 36 | 144 |
| Electricity demand | 36 | 36 | 36 | 36 | 144 |

Total Ember records: **2,664**.

Relevant fields:

| Dataset | Important fields |
|---|---|
| Electricity generation | entity, entity_code, date, series, generation_twh |
| Power-sector emissions | entity, entity_code, date, series, emissions_mtco2 |
| Carbon intensity | entity, entity_code, date, emissions_intensity_gco2_per_kwh |
| Electricity demand | entity, entity_code, date, demand_twh |

Natural keys:

- Generation: `(entity_code, date, series)`
- Emissions: `(entity_code, date, series)`
- Carbon intensity: `(entity_code, date)`
- Electricity demand: `(entity_code, date)`

Validation results:
- All four countries returned 36 months.
- No null values in validated datasets.
- No duplicate natural keys.
- Generation and emissions have matching entity/date/series keys.
- Aggregate series were excluded using `is_aggregate_series=false`.
- No aggregate and individual series should be combined in the same calculation.

Important semantic notes:

1. Ember generation and emissions use `emissions_mtco2`. Do not rename this field to `emissions_mtco2e`.
2. Carbon intensity is measured in `gCO2/kWh`.
3. Electricity demand is measured in `TWh`.
4. Germany's `Net imports` series may contain positive and negative values. Preserve this series, but do not treat it as a conventional electricity generation source or include it in the generation-mix denominator.
5. Do not interpret zero emissions in the `Net imports` series as proof that imported electricity has zero lifecycle emissions.
6. Indonesia is excluded because the required monthly Ember coverage was unavailable during exploration.
7. Philippines data is available through the monthly data endpoint even though its initial entity-options lookup did not return the expected result. Use the verified entity code `PHL`.

### 5. Expected Data Volume

| Source | Dataset | Expected Records |
|---|---|---:|
| Open-Meteo | Daily weather | 4,384 |
| Ember | Electricity generation | 1,188 |
| Ember | Power-sector emissions | 1,188 |
| Ember | Carbon intensity | 144 |
| Ember | Electricity demand | 144 |
| **Total** | | **7,048** |

This is the expected historical record count before transformations and aggregations.

### 6. Architecture

The planned architecture:

API Sources → Bronze → Silver → Gold

**Bronze**
- Preserve original API JSON responses.
- Keep source-level data and metadata.
- Avoid business transformations.
- Store raw data in MinIO.

**Silver**
- Parse and normalize API responses.
- Standardize column names and data types.
- Apply data quality checks.
- Remove duplicates using natural keys.
- Store cleaned datasets as Parquet with Snappy compression.

**Gold**
- Build analytical models using DuckDB and dbt.
- Create integrated monthly energy and climate models.
- Prepare datasets for Metabase dashboards.

### 7. Incremental Ingestion Strategy

Initial historical load:
- Weather: 2023-01-01 through 2025-12-31.
- Ember: 2023-01 through 2025-12.

Subsequent ingestion:

**Open-Meteo**
- Use a configurable rolling seven-day lookback.
- Re-fetch recent dates to accommodate potential updates.
- Deduplicate using `(location_id, observation_date)`.

**Ember**
- Re-fetch the latest three available months.
- Deduplicate using dataset-specific natural keys.
- Do not assume that this lookback guarantees capture of all historical revisions.

These are initial engineering assumptions, not official source revision guarantees.

### 8. Technical Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| HTTP Client | HTTPX |
| Data Validation | Pydantic |
| Data Processing | Polars |
| Storage Format | Parquet Snappy |
| Object Storage | MinIO |
| Analytical Database | DuckDB |
| Transformation | dbt-duckdb |
| Orchestration | Python CLI |
| Dashboard | Metabase |
| Containerization | Docker Compose |
| Testing | Pytest |

### 9. MVP Exclusions

The MVP will not include:
- Apache Spark
- Apache Kafka
- Kubernetes
- Airflow
- Redis
- PostgreSQL warehouse
- Heavy streaming infrastructure
- Great Expectations

The goal is to demonstrate practical data engineering capabilities without requiring excessive laptop resources.

### 10. Planned Dashboards

1. Energy Overview
2. Renewable Energy
3. Climate Overview
4. Energy & Climate Comparison

### 11. Known Limitations

- Weather data represents selected city-level grid locations, not nationwide weather observations.
- Weather and electricity datasets have different granularities.
- Monthly integration must aggregate daily weather data before joining with monthly electricity data.
- Weather and electricity measurements have different geographic scopes.
- Ember series semantics must be respected, especially aggregate series and net imports.
- Historical data may be revised by source providers.
- The initial incremental lookback windows are configurable engineering assumptions.

### 12. Phase 1 Acceptance Status

| Requirement | Result |
|---|---|
| Open-Meteo API connectivity | PASS |
| Four weather locations | PASS |
| Weather date coverage | PASS |
| Weather variable availability | PASS |
| Weather null and duplicate checks | PASS |
| Weather units | PASS |
| Weather timezone | PASS |
| Ember API connectivity | PASS |
| Four electricity entities | PASS |
| Five monthly datasets | PASS |
| Ember date coverage | PASS |
| Ember natural-key validation | PASS |
| Generation/emissions key consistency | PASS |
| Aggregate-series handling | PASS |

**Final status: PHASE 1 PASSED**

The project is ready to proceed to Phase 2: Repository Foundation.