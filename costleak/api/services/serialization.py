from dataclasses import asdict, is_dataclass
from decimal import Decimal
from datetime import date, datetime
from enum import Enum


def serialize(value):

    if isinstance(value, Enum):
        return serialize(value.value)

    if isinstance(value, Decimal):
        return str(value)

    if isinstance(value, (date, datetime)):
        return value.isoformat()

    if hasattr(value, "to_dict"):
        return serialize(value.to_dict())

    if is_dataclass(value):
        return serialize(asdict(value))

    if isinstance(value, dict):
        return {
            str(key): serialize(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [serialize(item) for item in value]

    if value is None or isinstance(
        value, (str, int, float, bool)
    ):
        return value

    raise TypeError(
        f"Unsupported serialization type: {type(value).__name__}"
    )
