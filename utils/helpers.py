"""Helper utility functions."""

import pandas as pd


def isfinite(value):
    """Check if value is finite."""
    try:
        return abs(value) != float('inf') and not pd.isna(value)
    except:
        return False

