# BlueSky Pre-Ingestion File Validations

## Overview

The pre-ingestion validation process (`validate_file_pre_ingestion.py`) performs a series of checks to ensure data quality and prevent ingestion failures. All validations are executed in sequence, and errors are collected to provide comprehensive feedback.

## Validation Steps

### 1. File Extension Validation

**Function**: `validate_file_extension_allowed()`

**Purpose**: Ensures that only supported file types are processed

**Checks**:
- File extension matches one of the allowed extensions: `.csv`, `.txt`, `.xlsx`
- Extension comparison is case-insensitive

**Error Type**: `InvalidFileExtensionError`

---

### 2. Empty File Validation

**Function**: `validate_file_not_empty()`

**Purpose**: Ensures file contains both headers and data rows

**Checks**:
- File has header row
- File has at least one data row beyond the header
- File can be successfully decoded

**Error Type**: `EmptyFileError`

---

### 3. File Format Validation

**Function**: `validate_file_format()`

**Purpose**: Validates the structural integrity of CSV/TXT files

**Applies To**: CSV and TXT files only (Excel files skip this validation)

**Checks**:
- File can be decoded as UTF-8
- All data rows have consistent column counts matching the header row
- Empty rows are ignored during validation
- CSV files use comma (`,`) delimiter
- TXT files use pipe (`|`) delimiter

**Error Type**: `CsvFormatError`

---

### 4. Column Header Validation

**Function**: `validate_column_headers_match()`

**Purpose**: Ensures file headers match the expected schema defined in the report configuration

**Checks**:
- All expected columns from the report config are present in the file
- No unexpected columns exist in the file that aren't in the schema
- Header comparison is case-insensitive (converted to uppercase)
- Headers are trimmed of whitespace

**Error Type**: `HeaderMismatchError`

---

### 5. Data Overwrite Check

**Function**: `check_data_overwrite_status()`

**Purpose**: Checks if data already exists for the given report date in the target Snowflake table

**Checks**:
- Target table exists in Snowflake
- Data exists for the specific `report_creation_date`

**Behavior**:
- **If data exists**: Logs a WARNING that existing data will be overwritten
- **If no data exists**: Logs an INFO message that this is a new data load
- This is informational only - does not block ingestion

**Error Type**: None (does not raise errors)
