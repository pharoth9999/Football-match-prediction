"""Convert raw numeric text without silently rounding invalid values."""
from pyspark.sql import functions as F


def parse_integer(column):
    """Return an integer for whole-number text, or null if it cannot be parsed."""
    value = F.trim(column)
    return F.when(value.rlike(r"^[+-]?\d+$"), value.try_cast("int"))
