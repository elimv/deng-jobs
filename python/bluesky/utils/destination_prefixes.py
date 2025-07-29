from datetime import date

MARRIOTT_SUPPLEMENTARY_DESTINATION_PREFIX = "marriott-supplementary/raw"
ORACLE_RNA_DESTINATION_PREFIX = "oracle-rna/raw"
MARRIOTT_FDF_DESTINATION_PREFIX = "marriott-fdf/raw"


def generate_destination_key(
    report_name: str, suffix: str, report_date: date, destination_prefix: str
) -> str:
    report_date_str = report_date.strftime("%Y-%m-%d")
    destination_key = (
        f"{destination_prefix}/{report_name}/{report_date_str}/{report_name}.{suffix.strip('.')}"
    )
    return destination_key
