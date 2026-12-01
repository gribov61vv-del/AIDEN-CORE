import unittest
from .registry import SensorRegistry
from .adapters.demo import DemoSensor
from .adapters.android_companion import AndroidCompanionSensors
from .fusion import fusion_report

class EyesTests(unittest.TestCase):
    def test_register_and_observe(self):
        registry = SensorRegistry()
        registry.register(DemoSensor())
        self.assertTrue(registry.describe()[0]['available'])
        obs = registry.observe('demo.manual', value=12.5, unit='V', note='test')
        self.assertEqual(obs[0].value, 12.5)
        self.assertEqual(fusion_report(obs)['fusion_status'], 'grouped_only')

    def test_companion_unavailable_without_android_app(self):
        adapter = AndroidCompanionSensors()
        self.assertFalse(adapter.available())

if __name__ == '__main__':
    unittest.main()