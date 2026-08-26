from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Generic, List, Mapping, Optional, TypeVar


class ActionType(str, Enum):
    ALERT_ACTIVATION = "alert-activation"
    ALERT_RESOLUTION = "alert-resolution"
    COMMAND_INVOCATION = "command-invocation"
    DATA_SAMPLE = "data-sample"
    METADATA_UPDATE = "metadata-update"
    RULE_EXECUTION = "rule-execution"
    SEND_EMAIL = "send-email"
    TIME_SERIES = "time-series"
    WEBHOOK = "webhook"


class TriggerType(str, Enum):
    ALERT_LIFECYCLE_EVENT = "alert-lifecycle-event"
    CRON = "cron"
    ENDPOINT_COMMAND_DISPATCHED = "endpoint-command-dispatched"
    ENDPOINT_COMMAND_RESULT_RECEIVED = "endpoint-command-result-received"
    ENDPOINT_CONFIG_UPDATED = "endpoint-config-updated"
    ENDPOINT_DATA_SAMPLES_RECEIVED = "endpoint-data-samples-received"
    ENDPOINT_METADATA_UPDATED = "endpoint-metadata-updated"
    ENDPOINT_TIME_SERIES_UPDATED = "endpoint-time-series-updated"


def _require_str(name: str, value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be str")
    return value


@dataclass(frozen=True)
class SecretUpsertRequest:
    key: str
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        _require_str("key", self.key)
        _require_str("value", self.value)

    def to_payload(self) -> dict[str, str]:
        return {"key": self.key, "value": self.value}


@dataclass(frozen=True)
class Secret:
    key: str
    value: str = field(repr=False)
    created_at: str
    updated_at: str

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "Secret":
        return cls(
            key=_require_str("key", payload["key"]),
            value=_require_str("value", payload["value"]),
            created_at=_require_str("createdAt", payload["createdAt"]),
            updated_at=_require_str("updatedAt", payload["updatedAt"]),
        )


@dataclass(frozen=True)
class SecretList:
    content: List[Secret]
    total_elements: int

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "SecretList":
        raw_content = payload.get("content", [])
        if not isinstance(raw_content, list):
            raise TypeError("content must be a list")
        if not all(isinstance(item, Mapping) for item in raw_content):
            raise TypeError("content items must be mappings")
        content = [Secret.from_dict(item) for item in raw_content]
        total_elements = payload.get("totalElements", len(content))
        if type(total_elements) is not int:
            raise TypeError("totalElements must be int")
        return cls(
            content=content,
            total_elements=total_elements,
        )


T = TypeVar("T")


@dataclass(frozen=True)
class ReResponse(Generic[T]):
    data: Optional[T]
    status_code: int
    headers: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        normalized = {
            str(name).lower(): str(value)
            for name, value in self.headers.items()
        }
        object.__setattr__(self, "headers", normalized)

    @property
    def location(self) -> Optional[str]:
        return self.headers.get("location")
