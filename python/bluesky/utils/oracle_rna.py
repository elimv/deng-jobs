from datetime import date

DESTINATION_PREFIX = "oracle-rna/raw"


def generate_destination_key(report_name: str, suffix: str, report_date: date) -> str:
    report_date_str = report_date.strftime("%Y-%m-%d")
    return f"{DESTINATION_PREFIX}/{report_name}/{report_date_str}/{report_name}.{suffix.strip('.')}"
