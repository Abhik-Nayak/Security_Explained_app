def short(value: str | None) -> str:
    """LOG HELPER: show only the first 12 characters of a secret value (never log full secrets)."""
    if not value:
        return str(value)
    return value[:12] + "..."
