import re


def norm(value):
    """'Service fee' -> 'SERVICE_FEE'. Used only for matching, never stored."""
    if value is None:
        return None
    return re.sub(r"\s+", "_", value.strip()).upper()
