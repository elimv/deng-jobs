import pandas as pd
from itertools import takewhile, zip_longest

from python.iadb.historical_sonder_unit_monthly_performance import (
    RAMP_INDICES,
    _has_too_few_trailing_twelve_month_bookable_days,
    _is_month_usable,
)
from python.iadb.utils import trailing_twelve_month


def get_ramp_indices(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Get coefficients defining the typical reduction of revenue for new units
    as they "ramp-up". The coefficients are specified by month.

    The indices are aligned with the data such that initial months with 0 revenue
    are ignored. In other words, the ramp indices start from the first month with
    revenue.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the revenue column
    :return: Ramp indices for the input dataframe
    """
    # Find first month of the ramp is the first month with short-term rental revenue
    short_term_rental_revenue = unit_df[revenue_column_name].cumsum()
    index_of_ramp_start = short_term_rental_revenue.searchsorted(0, side="right")

    # Pad months before start of ramp with zeros
    padded_ramp_indices = [0.0] * index_of_ramp_start + RAMP_INDICES

    # Add indices to ramp indices to align with the dataframe
    zipped = zip_longest(unit_df.index, padded_ramp_indices)
    indexed_data = takewhile(lambda el: el[0] is not None, zipped)
    ramp_indices = pd.Series(dict(indexed_data))

    # Fill months without a ramp coefficient with a value of 1.0
    ramp_indices.fillna(value=1.0, inplace=True)
    return ramp_indices


def get_deseasonalized_str_revenue(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Compute short term rental revenue adjusted for seasonality.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the column of revenue to deseasonalize
    :return: Revenue adjusted for seasonality for each row in the input dataframe
    """
    deramped_str = unit_df[revenue_column_name] / unit_df["seasonality_index"]
    return deramped_str.fillna(0)


def get_deramped_str_revenue(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Compute short term rental revenue adjusted for ramp-up of new units.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the column of revenue to deramp
    :return: Revenue adjusted for ramp-up for each row in the input dataframe
    """
    deramped_str = unit_df[revenue_column_name] / unit_df["ramp_index"]
    return deramped_str.fillna(0)


def get_fully_adjusted_str_revenue(unit_df: pd.DataFrame, *, revenue_column_name: str) -> pd.Series:
    """Compute fully adjusted short term rental revenue.

    Fully adjusted revenue is adjusted for seasonality and ramp-up.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param revenue_column_name: Name of the column of revenue to fully adjust
    :return: Fully adjusted revenue for each row in the input dataframe
    """
    adjustment = unit_df["ramp_index"] * unit_df["seasonality_index"]
    fully_adjusted_str = unit_df[revenue_column_name] / adjustment
    return fully_adjusted_str.fillna(0)


def get_ttm_official_str_revenue(
    unit_df: pd.DataFrame,
    *,
    unadjusted_revenue_column_name: str,
    adjusted_revenue_column_name: str,
) -> pd.Series:
    """Compute the "official" short-term rental revenue. The official revenue
        is selected from adjusted and unadjusted revenues based on whether
        there are sufficient number of bookable days over the previous 12 months.

        - If there are >= 300 bookable days over the last 12 months then revenue does
            not need to be adjusted
        - If there are < 300 bookable days over the last 12 months then revenue needs
            to be adjusted for account for seasonality (and ramp-up)

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :param unadjusted_revenue_column_name: Name of the unadjusted revenue column
    :param adjusted_revenue_column_name: Name of the adjusted revenue column
    :return: A pandas Series containing the "official" revenue according to the heuristic
        described above
    """
    has_usable_month_in_last_year = trailing_twelve_month(_is_month_usable(unit_df))
    should_use_fully_adjusted = _has_too_few_trailing_twelve_month_bookable_days(unit_df)

    fully_adjusted_ttm_revenue = unit_df[adjusted_revenue_column_name]
    unadjusted_ttm_revenue = unit_df[unadjusted_revenue_column_name]

    official_ttm_revenue = fully_adjusted_ttm_revenue.where(
        cond=should_use_fully_adjusted, other=unadjusted_ttm_revenue
    ).copy()

    # If there are no usable months in the last 12 months,
    # then there should be no official ttm revenue
    official_ttm_revenue[~has_usable_month_in_last_year] = None

    return official_ttm_revenue


def get_official_bookable_days(
    unit_df: pd.DataFrame,
) -> pd.Series:
    """Compute "official" bookable days.

    The "official" count of bookable days only includes months that either have
    1) >= 300 bookable days in the last 12 months, or 2) > 7 bookable days in
    the current month.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: count of official bookable days in a month
    """
    has_enough_bookable_days_in_month = unit_df["usable_month"]
    has_usable_month_in_last_year = unit_df["has_usable_month_in_last_year"]

    official_bookable_days = unit_df["bookable_days"].copy()

    month_should_be_included = has_enough_bookable_days_in_month | has_usable_month_in_last_year
    official_bookable_days[~month_should_be_included] = None

    bookable_days_should_be_excluded = (
        ~has_enough_bookable_days_in_month & has_usable_month_in_last_year
    )
    official_bookable_days[bookable_days_should_be_excluded] = 0

    return official_bookable_days


def get_is_usable_month(unit_df):
    has_enough_bookable_days_in_month = _is_month_usable(unit_df)
    return has_enough_bookable_days_in_month
