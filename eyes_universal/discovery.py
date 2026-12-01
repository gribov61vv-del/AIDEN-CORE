"""Read-only inventory of explicitly exposed Android/Linux sensor interfaces.

No network scanning, camera activation, microphone capture or device probing.
"""
from pathlib import Path

ROOTS = (Path('/sys/bus/iio/devices'), Path('/sys/class/sensors'),
         Path('/dev'))

SAFE_DEVICE_PREFIXES = ('video', 'iio:', 'input', 'sensors')

def discover_local_interfaces():
    found = []
    for root in ROOTS[:2]:
        if root.exists():
            try:
                for item in sorted(root.iterdir()):
                    found.append({'kind': 'sysfs_sensor_interface', 'path': str(item)})
            except OSError:
                pass
    dev = ROOTS[2]
    if dev.exists():
        try:
            for item in sorted(dev.iterdir()):
                if item.name.startswith(SAFE_DEVICE_PREFIXES):
                    found.append({'kind': 'device_node_candidate', 'path': str(item)})
        except OSError:
            pass
    return found
