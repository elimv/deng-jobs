import pandas as pd
from itertools import takewhile, zip_longest

from python.iadb import utils
from python.iadb.utils import trailing_twelve_month

RAMP_INDICES = [
    0.720,
    0.870,
    0.920,
    0.945,
    0.960,
    0.970,
    0.977,
    0.983,
    0.987,
    0.990,
    0.993,
    0.995,
    0.997,
    0.999,
    1.000,
]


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
    index_level_name: str = "month_date",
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
    :param index_level_name: Name of the index level to use (Default: 'month_date')
    :return: A pandas Series containing the "official" revenue according to the heuristic
        described above
    """
    should_use_fully_adjusted = has_too_few_trailing_twelve_month_bookable_days(
        unit_df, index_level_name=index_level_name
    )

    fully_adjusted_ttm_revenue = unit_df[adjusted_revenue_column_name]
    unadjusted_ttm_revenue = unit_df[unadjusted_revenue_column_name]

    official_ttm_revenue = fully_adjusted_ttm_revenue.where(
        cond=should_use_fully_adjusted, other=unadjusted_ttm_revenue
    ).copy()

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


def is_month_usable(unit_df: pd.DataFrame) -> pd.Series:
    """Return a pandas Series that specifies whether the month
    has enough bookable days to be considered usable.

    :param unit_df: A pandas dataframe of the monthly performance of a single unit
    :return: A pandas Series containing boolean values
    """
    return unit_df["bookable_days"] > 7


def has_too_few_trailing_twelve_month_bookable_days(
    unit_df: pd.DataFrame, *, index_level_name: str = "month_date"
) -> pd.Series:
    """Compute a series of boolean values specifying when there are too few
        bookable days in the previous 12 months.

        This helper function applies the heuristic to be used to select
        whether adjusted/unadjusted revenues should be reported.

    :param unit_df: A pandas DataFrame of performance for a single unit
        containing a `bookable_days` column
    :param index_level_name: Name of the index level to use (Default: 'month_date')
    :return: A dataframe reporting the heuristic for "too few bookable days"
    """
    usable_bookable_days_ttm = utils.trailing_twelve_month(
        unit_df["bookable_days"],
        selector=unit_df["is_month_usable"],
        index_level_name=index_level_name,
    )

    has_too_few_bookable_days = usable_bookable_days_ttm < 300
    return has_too_few_bookable_days
