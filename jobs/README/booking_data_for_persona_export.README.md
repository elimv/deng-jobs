# booking_data_for_persona_export

## Description
This Airflow DAG orchestrates a data pipeline that exports booking and persona verification data for automated ID verification processing. The pipeline consists of two main steps:

1. **dbt Model Execution**: Builds the `persona_export` model that transforms and aggregates booking data with persona verification information
2. **Data Export**: Exports the processed data from Snowflake to S3 as CSV files

The purpose of this job is to proactively send curated booking data to Persona (our external verification provider), leveraging their ID verification model and workflow to help Sonder reduce the workload of manual review during the ID verification process.

## Pipeline Architecture

### Step 1: dbt Model Build (`build_persona_dbt_models`)
- **Command**: `dbt build --target {{env.config_env}} --profiles-dir dbt/persona/.dbt --project-dir dbt/persona`
- **Purpose**: Transforms raw booking and persona data into a curated export-ready dataset
- **Output**: Creates/updates the `dwh_<env>.persona.booking_export` table in Snowflake

### Step 2: Data Export (`booking_data_for_persona_export`)
- **Command**: Python data acquisition module that reads from Snowflake and writes to S3
- **Configuration**: Uses environment-specific YAML files in `python/data_acquisition/booking_data_for_persona_export/<env>/`

## Data Sources
The dbt model combines data from multiple Snowflake schemas:
- **Persona verification data**: `prod_repl.hodor_public.persona_inquiry`, `persona_check`, `persona_transactions`
- **Booking data**: `prod_repl.hodor_public.booking`, `core_data_models.common.fact_reservation`
- **Risk analysis**: `prod_repl.hodor_public.risk_analyses`, `risk_factors`
- **Guest profiles**: `prod_repl.hodor_public.account`, `guest_profile`
- **Payment data**: `prod_repl.flatbook.revenue_*`, `prod_repl.chargebud_public.charge`
- **Property dimensions**: `core_data_models.common.dim_property`, `dim_room_type`

## Target
Data is exported to environment-specific S3 buckets:
- **Development**: `sonder-persona-sonder-dev-data`
- **Staging**: `sonder-persona-sonder-staging-data`
- **Production**: `sonder-persona-sonder-prod-data`

**S3 Path Structure:**
- Prefix: `sonder-persona/working/booking-data`
- Format: CSV files with UUID suffixes for uniqueness

## Exported Data Schema
The CSV export contains the following columns:
- `persona_inquiry_id` - Unique identifier for persona verification inquiry
- `external_booking_id` - External booking reference ID
- `booked_day_of_week` - Day of week when booking was made
- `rental_site_name` - Booking channel/platform name
- `city` - Property city location
- `sleeps` - Number of guests the property accommodates
- `bedroom_count` - Number of bedrooms in the property
- `guest_account_id` - Guest account identifier
- `date_of_birth` - Guest date of birth
- `age_at_check_in` - Calculated age at check-in date
- `stripe_risk_score` - Stripe payment risk assessment score
- `ts_flags` - Trust and safety flags (pipe-separated)
- `previous_booked_stays` - Count of previous bookings by guest

## Business Logic & Filters
The pipeline applies sophisticated filtering to identify bookings that need review while excluding high-risk cases:
- Only `verification_needs_review` status bookings
- Future check-ins only (after current date)
- Excludes European cities and certain risk flags
- Excludes recent bookings (within 24 hours)
- Removes duplicate guest accounts
- Filters out cancelled/dead reservations

## Schedule & SLA
- **Schedule**: Daily at 14:00 UTC (9:00 AM EST) via cron: `'0 14 * * *'`
- **SLA**: Results are not urgently required; daily processing is sufficient
- **Owner**: GASP (Growth Analytics & Strategic Partnerships)

## Idempotency
This job can be safely re-run as it creates new files with UUID suffixes, ensuring no data overwrites occur.

## Dependencies
- **Upstream**: No external job dependencies
- **Internal**: The dbt step must complete successfully before the export step runs
- **Infrastructure**: Requires Snowflake and S3 access permissions

## Environment Variables
- `SNOWFLAKE_USER` - Snowflake authentication username
- `SNOWFLAKE_PASSWORD` - Snowflake authentication password  
- `CONFIG_ENV` - Environment configuration (dev/stage/prod)

## Error Handling
- **Retries**: 0 (failures require manual investigation)
- **Alerts**: Configured based on environment priority level
- **Monitoring**: Standard Airflow DAG monitoring and alerting

## Links
- **Asana Request**: https://app.asana.com/0/1201625337146601/1202980314893130/f
- **dbt Project**: `dbt/persona/`
- **Data Acquisition Config**: `python/data_acquisition/booking_data_for_persona_export/`
