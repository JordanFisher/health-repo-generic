"""ID generation for Health-Repo entities."""

import secrets
import string
from datetime import UTC, datetime

BASE62 = string.digits + string.ascii_lowercase + string.ascii_uppercase


def _base62_encode(num: int, length: int) -> str:
    """Encode integer to base62 string of fixed length."""
    result = []
    for _ in range(length):
        result.append(BASE62[num % 62])
        num //= 62
    return "".join(reversed(result))


def generate_id() -> str:
    """
    Generate unique ID in format YYMM-XXXXX.

    Examples: 2511-a7Kp3, 2512-Bx9mQ

    ~916M combinations per month, collision-safe for our scale.
    """
    now = datetime.now(UTC)
    prefix = f"{now.year % 100:02d}{now.month:02d}"
    suffix = _base62_encode(secrets.randbelow(62**5), 5)
    return f"{prefix}-{suffix}"


def parse_id(entity_id: str) -> tuple[int, int, str]:
    """
    Parse an entity ID into its components.

    Returns:
        Tuple of (year, month, random_suffix)

    Raises:
        ValueError: If ID format is invalid
    """
    if len(entity_id) != 10 or entity_id[4] != "-":
        raise ValueError(f"Invalid ID format: {entity_id}")

    try:
        year = int(entity_id[0:2]) + 2000
        month = int(entity_id[2:4])
        suffix = entity_id[5:]
    except ValueError as e:
        raise ValueError(f"Invalid ID format: {entity_id}") from e

    if not (1 <= month <= 12):
        raise ValueError(f"Invalid month in ID: {entity_id}")

    return year, month, suffix
