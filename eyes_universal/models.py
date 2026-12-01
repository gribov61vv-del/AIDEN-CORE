from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any
import uuid

@dataclass
class Observation:
    sensor_id: str
    modality: str
    value: Any
    unit: str | None = None
    source: str | None = None
    timestamp: str | None = None
    confidence: float | None = None
    metadata: dict | None = None
    observation_id: str | None = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now(timezone.utc).isoformat()
        if self.observation_id is None:
            self.observation_id = str(uuid.uuid4())
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError('confidence must be between 0 and 1')

    def to_dict(self):
        return asdict(self)
