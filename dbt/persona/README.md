# Persona Data Export Pipeline

This project implements a data pipeline for exporting booking and persona verification data for further analysis and processing.

## Overview

The pipeline consists of two main components:

1. **dbt Model**: Transforms and aggregates booking data with persona verification information
2. **Data Export**: Moves the processed data from Snowflake to S3 for downstream consumption

## Project Structure

```
dbt/persona/                          # dbt project for data transformation
├── models/
│   ├── booking_export.sql           # Main model for persona export data
│   └── schema.yml                   # Model documentation
└── README.md                        # This file

python/data_acquisition/booking_data_for_persona_export/
└── stage/
    └── snowflake_to_s3.yaml        # Configuration for Snowflake to S3 export
```

## Data Model

The `booking_export` model creates a comprehensive dataset that includes:

- **Booking Information**: External booking IDs, check-in dates, booking channels
- **Property Details**: City, bedroom count, sleeps capacity
- **Guest Data**: Account IDs, demographics, age at check-in
- **Risk Assessment**: Stripe risk scores, trust & safety flags
- **Persona Verification**: Persona inquiry IDs and verification states
- **Booking History**: Previous booked stays count

### Key Filters Applied

The model applies several business logic filters:
- Only includes bookings with `verification_needs_review` status
- Excludes cancelled reservations and dead inquiries
- Filters out European cities (Amsterdam, Rome, Venice, etc.)
- Excludes certain risk flags (manual ID verification required, background checks, etc.)
- Only future check-ins (after current date)
- Excludes recent bookings (within last 24 hours)
- Removes duplicate guest accounts

## Usage

### Running the dbt Model

```bash
# Navigate to the dbt project directory
cd dbt/persona

# Install dependencies (if any)
dbt deps

# Run the model
dbt run

# Run tests
dbt test
```

### Data Export to S3

The processed data is automatically exported to S3 using the configuration in:
`python/data_acquisition/booking_data_for_persona_export/<env>/snowflake_to_s3.yaml`

**Export Details:**
- **Source**: Snowflake table `dwh<env>>.persona.booking_export`
- **Target**: S3 bucket `sonder-persona-sonder-<env>-data`
- **Format**: CSV files
- **Path**: `sonder-persona/working/booking-data/`

### Output Schema

The exported CSV contains the following columns:
- `persona_inquiry_id`
- `external_booking_id`
- `booked_day_of_week`
- `rental_site_name`
- `city`
- `sleeps`
- `bedroom_count`
- `guest_account_id`
- `date_of_birth`
- `age_at_check_in`
- `stripe_risk_score`
- `ts_flags`
- `previous_booked_stays`

## Data Sources

The model combines data from multiple sources:
- Persona verification inquiries and checks
- Booking and reservation data
- Risk analysis and factors
- Guest profiles and account information
- Payment and risk scoring data (Stripe)
- Property and room type dimensions

## Notes

- The pipeline is designed to identify bookings that need manual review while excluding high-risk cases
- Data is filtered to focus on domestic US bookings only
- The model ensures one row per guest account to avoid duplicate processing
