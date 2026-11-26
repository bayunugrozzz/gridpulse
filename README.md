# GridPulse — Energy & Climate Analytics Platform

**A lightweight data engineering platform that integrates historical weather and electricity data to explore the relationship between climate conditions, electricity generation, energy demand, and power-sector emissions.**

---

## Overview

GridPulse is an end-to-end data engineering project designed to transform publicly available weather and electricity datasets into structured, analytics-ready data.

The platform integrates historical weather observations from Open-Meteo with monthly electricity and emissions data from Ember. It processes these datasets through a Bronze–Silver–Gold architecture, applies data quality checks, manages incremental ingestion, and produces an analytical data mart using DuckDB and dbt.

The resulting data model connects city-level weather observations with country-level electricity metrics, enabling comparative analysis across four countries over a three-year period.

The project emphasizes practical data engineering principles:

- Multi-source data integration.
- Layered data architecture.
- Incremental data processing.
- Data validation and quality controls.
- Columnar storage and analytical transformations.
- SQL-based dimensional modeling.
- Lightweight analytics and visualization.

## Project Objectives

The main objectives of GridPulse are to:

1. Build a reproducible pipeline that integrates data from multiple public APIs.
2. Implement a lightweight Bronze–Silver–Gold data architecture.
3. Apply schema enforcement, validation, and deterministic data processing.
4. Support incremental ingestion without repeatedly processing the entire historical dataset.
5. Transform raw datasets into a unified analytical data mart.
6. Provide an interactive dashboard for exploring energy and climate indicators.

## Architecture

GridPulse follows a lightweight medallion architecture.

```mermaid
flowchart TD
    A["Open-Meteo Historical Weather API"]
    B["Ember Electricity Data API"]

    A --> C["Python Ingestion Pipeline"]
    B --> C

    C --> D["Bronze Layer<br/>Raw JSON in MinIO"]

    D --> E["Silver Layer<br/>Validated Parquet"]
    E --> F["Data Quality Checks"]

    F --> G["DuckDB Warehouse"]
    G --> H["dbt Transformations"]

    H --> I["Staging Models"]
    I --> J["Intermediate Models"]
    J --> K["Gold Data Mart"]

    K --> L["Metabase Dashboard"]
```

### Data Flow

**1. Source Ingestion**

Historical weather and electricity datasets are retrieved from their respective public APIs through Python ingestion components.

**2. Bronze Layer**

Raw API responses are preserved as JSON objects in MinIO. This layer retains the original source payloads and separates ingestion from downstream transformations.

**3. Silver Layer**

Raw datasets are transformed into structured Parquet files using Polars.

Processing includes data type normalization, schema validation, deterministic deduplication, and date-based partitioning.

Parquet files use Snappy compression.

**4. Gold Layer**

DuckDB serves as the analytical warehouse, while dbt manages SQL transformations across staging, intermediate, and mart models.

**5. Analytics**

The final analytical mart is exposed to Metabase, where users can explore weather, electricity, and emissions indicators through an interactive dashboard.

## Data Sources & Coverage

GridPulse integrates two primary data sources.

| Source | Data Domain | Granularity |
|---|---|---|
| Open-Meteo Historical Weather API | Weather observations | Daily |
| Ember Electricity Data API | Electricity generation, emissions, carbon intensity, and demand | Monthly |

### Geographic Coverage

The project covers four countries and four corresponding cities.

| Country | Entity Code | City |
|---|---|---|
| Thailand | THA | Bangkok |
| Philippines | PHL | Manila |
| Australia | AUS | Sydney |
| Germany | DEU | Berlin |

**Historical coverage:** January 2023 – December 2025.

The integration uses 36 monthly periods for each country and location.

Indonesia is excluded from the integrated electricity analysis because the required monthly electricity data is not available in the selected Ember dataset.

### Dataset Overview

| Dataset Domain | Records |
|---|---:|
| Weather observations | 4,384 |
| Electricity and emissions datasets | 2,664 |
| **Total source records** | **7,048** |

The weather dataset contains 1,096 daily observations per location.

The electricity datasets include:

- Electricity generation by energy series.
- Power-sector emissions.
- Emissions intensity.
- Electricity demand.

Net imports are retained as a separate electricity flow metric rather than being treated as electricity generation.

## Data Processing

### Bronze Layer

The Bronze layer preserves the raw API responses in MinIO.

Its primary responsibilities are:

- Retaining original source payloads.
- Separating raw ingestion from transformation logic.
- Providing a persistent source-data layer.
- Supporting downstream reprocessing.

### Silver Layer

The Silver layer uses Polars to transform raw JSON data into analytical Parquet datasets.

Key processing responsibilities include:

- Schema enforcement.
- Data type normalization.
- Date and timestamp handling.
- Deterministic deduplication.
- Data quality validation.
- Partitioned Parquet storage.

The Silver layer contains structured datasets ready for analytical transformations.

### Incremental Processing

GridPulse implements incremental ingestion strategies to reduce unnecessary API requests and processing overhead.

| Source | Incremental Strategy |
|---|---|
| Open-Meteo | Rolling 7-day lookback |
| Ember | Re-fetch the latest 3 months |

The weather pipeline revisits a short rolling window to accommodate recent data changes.

The electricity pipeline refreshes the latest three monthly periods to account for updated source records.

This approach balances data freshness with lightweight resource consumption.

## Data Quality & Reliability

Data quality checks are integrated into the processing workflow rather than being treated as a separate reporting activity.

The pipeline validates important data characteristics before analytical consumption.

Key validation areas include:

- Schema consistency.
- Required field availability.
- Null-value checks.
- Duplicate detection.
- Data type consistency.
- Date and period validation.
- Dataset-level record checks.

The project also maintains pipeline execution metadata in DuckDB.

Metadata tables include:

- `pipeline_runs`
- `pipeline_state`

These tables support execution tracking and incremental processing state management.

## Analytical Modeling with dbt

dbt manages the SQL transformation layer inside the DuckDB warehouse.

The project organizes transformations into three logical layers.

| Layer | Models | Responsibility |
|---|---:|---|
| Staging | 5 | Source normalization and standardized column selection |
| Intermediate | 4 | Monthly aggregation and domain-level integration |
| Marts | 1 | Final analytical data model |
| **Total** | **10** | |

### Staging

Staging models standardize the Silver datasets into consistent analytical structures.

### Intermediate

Intermediate models aggregate weather and electricity metrics into monthly analytical datasets.

These models establish the appropriate analytical grain before integration.

### Gold Data Mart

The final model is:

`fct_monthly_energy_climate`

It integrates city-level monthly weather observations with country-level electricity and emissions metrics.

The resulting dataset contains:

| Attribute | Value |
|---|---:|
| Countries | 4 |
| Locations | 4 |
| Monthly periods | 36 |
| Records | 144 |
| Columns | 25 |

The mart includes:

**Geographic dimensions**
- Country
- Entity code
- Location ID
- City
- Timezone
- Latitude and longitude
- Elevation

**Weather metrics**
- Average temperature
- Maximum temperature
- Minimum temperature
- Relative humidity
- Precipitation
- Wind speed
- Shortwave radiation
- Observation days

**Electricity metrics**
- Total electricity generation
- Net imports
- Generation series count
- Electricity demand

**Emissions metrics**
- Total power-sector emissions
- Net-import emissions
- Emissions series count
- Emissions intensity

### Analytical Grain Considerations

An important modeling consideration is the difference between weather and electricity data granularity.

- Weather metrics are measured at the city-month level.
- Electricity and emissions metrics are measured at the country-month level.

Consequently, country-level metrics are repeated across city records when integrated into the final mart.

Analytical queries must therefore deduplicate country-month records before aggregating national electricity or emissions metrics.

This prevents double counting when multiple city records belong to the same country and reporting period.

## Dashboard & Analytics

The final analytical mart is connected to Metabase to provide an interactive dashboard.

**Dashboard:** GridPulse — Energy & Climate Analytics

The dashboard contains 16 visualizations organized into four analytical sections.

### 1. Executive Overview

Provides a high-level summary of the integrated dataset.

- Total countries.
- Total locations.
- Average temperature.
- Average carbon intensity.
- Total electricity demand.

### 2. Weather Analytics

Explores monthly weather patterns across the selected locations.

- Monthly average temperature.
- Monthly precipitation.
- Monthly relative humidity.
- Monthly maximum wind speed.

### 3. Electricity Analytics

Examines electricity production, cross-border electricity flows, and energy demand.

- Monthly electricity generation.
- Generation versus net imports.
- Monthly electricity demand.

### 4. Emissions Analytics

Provides insight into power-sector emissions and carbon intensity.

- Monthly power-sector emissions.
- Monthly carbon intensity.
- Total emissions by country.
- Carbon intensity by country.

The dashboard is designed to support comparisons across countries, locations, and historical periods.

## Technology Stack

| Category | Technology | Purpose |
|---|---|---|
| Programming Language | Python 3.12 | Pipeline implementation and CLI |
| Data Processing | Polars | Data transformation and validation |
| Object Storage | MinIO | Bronze raw-data storage |
| File Format | Parquet | Columnar analytical storage |
| Compression | Snappy | Parquet compression |
| Data Warehouse | DuckDB | Analytical storage and SQL execution |
| Transformation | dbt | SQL modeling and testing |
| Visualization | Metabase | Interactive analytics dashboard |
| Containerization | Docker Compose | Lightweight service management |
| Testing | pytest | Automated application testing |
| Code Quality | Ruff | Linting and code quality checks |

## Application Interface

GridPulse provides a command-line interface for interacting with the data pipeline.

The CLI exposes the following main commands:

| Command | Responsibility |
|---|---|
| `version` | Display application version |
| `ingest` | Execute source ingestion |
| `run` | Execute the pipeline workflow |
| `quality` | Run data quality checks |

The CLI provides a consistent application entry point and separates operational workflows from individual pipeline components.

## Validation & Testing

Automated tests are used to validate application behavior and important pipeline components.

The project includes coverage for:

- Configuration handling.
- Source ingestion.
- Storage operations.
- Data transformation.
- Data quality validation.
- Incremental processing.
- Metadata management.
- CLI behavior.

At the CLI integration checkpoint, the regression test suite completed with:

**240 tests passed.**

Ruff checks also completed successfully.

The dbt transformation layer was validated with:

- 10 successful model executions.
- 15 successful dbt tests.
- 144 records in the final analytical mart.
- No duplicate records at the intended mart grain.

## Project Highlights

GridPulse demonstrates practical data engineering capabilities through:

- Integration of multiple external data sources.
- Bronze–Silver–Gold data architecture.
- Object storage with MinIO.
- Efficient columnar processing with Polars and Parquet.
- Incremental ingestion strategies.
- Data quality validation.
- Pipeline metadata and execution state management.
- SQL-based analytical modeling with dbt.
- DuckDB-powered analytical warehousing.
- Interactive dashboard development with Metabase.
- Resource-conscious architecture using lightweight components.

## Project Status

**Core pipeline, analytical modeling, CLI, and dashboard implemented.**

The project is designed as a lightweight end-to-end data engineering portfolio project, demonstrating how multiple public datasets can be transformed into a unified analytical product without requiring a heavy distributed processing environment.

---

*GridPulse — Turning weather and electricity data into analytical insights.*