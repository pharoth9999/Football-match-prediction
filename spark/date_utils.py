"""Date parsing shared by the match and fixture cleaning steps."""
from pyspark.sql import functions as F


def parse_match_date(column):
    """Parse ISO dates or month/day/year dates. Return null for invalid input."""
    value = F.trim(column)
    iso = F.when(
        value.rlike(r"^\d{4}-\d{2}-\d{2}$"),
        F.try_to_timestamp(value, F.lit("yyyy-MM-dd")).cast("date"),
    )
    us = F.when(
        value.rlike(r"^\d{1,2}/\d{1,2}/\d{4}$"),
        F.try_to_timestamp(value, F.lit("M/d/yyyy")).cast("date"),
    )
    return F.coalesce(iso, us)
