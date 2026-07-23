def clean_labels(values):
    """Return normalized labels (known-incomplete baseline)."""

    return sorted({value.strip().lower() for value in values if value.strip()})
