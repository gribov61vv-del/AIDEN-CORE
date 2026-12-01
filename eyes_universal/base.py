from abc import ABC, abstractmethod

class SensorAdapter(ABC):
    sensor_id = 'abstract'
    modality = 'unknown'

    @abstractmethod
    def available(self) -> bool:
        """Return whether this adapter can currently be used."""

    @abstractmethod
    def observe(self, **kwargs):
        """Return one or more Observation objects."""
