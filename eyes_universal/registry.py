from .models import Observation

class SensorRegistry:
    def __init__(self):
        self._adapters = {}

    def register(self, adapter):
        if not getattr(adapter, 'sensor_id', None):
            raise ValueError('adapter needs sensor_id')
        if adapter.sensor_id in self._adapters:
            raise ValueError(f'duplicate sensor_id: {adapter.sensor_id}')
        self._adapters[adapter.sensor_id] = adapter

    def describe(self):
        rows = []
        for key, adapter in self._adapters.items():
            try:
                ready = bool(adapter.available())
                error = None
            except Exception as exc:
                ready, error = False, str(exc)
            rows.append({'sensor_id': key, 'modality': adapter.modality,
                         'available': ready, 'error': error})
        return rows

    def observe(self, sensor_id, **kwargs):
        if sensor_id not in self._adapters:
            raise KeyError(f'unknown sensor: {sensor_id}')
        adapter = self._adapters[sensor_id]
        if not adapter.available():
            raise RuntimeError(f'sensor unavailable: {sensor_id}')
        result = adapter.observe(**kwargs)
        if isinstance(result, Observation):
            return [result]
        return list(result)
