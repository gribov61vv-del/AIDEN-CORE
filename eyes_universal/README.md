# AIDEN EYES UNIVERSAL 0.2.0

Модульная система приёма наблюдений из независимых физических каналов.

## Готово
- Observation: время, источник, единицы, уверенность, метаданные.
- Реестр адаптеров, безопасная инвентаризация локальных интерфейсов.
- Демонстрационный ручной адаптер и группировка наблюдений без выдуманного объединения величин.
- Android camera adapter через Termux:API: информация о камерах и одиночный снимок только по явному вызову.
- Android sensors adapter через termux-sensor: чтение только по явному вызову.
- Loopback status API: 127.0.0.1:8005/status, ручной запуск.

## Тесты
Из `~/AIDEN-CORE`:
```sh
python -m unittest eyes_universal.test_core -v
python -m compileall -q eyes_universal
```

## Камера
```python
from eyes_universal.adapters.android_camera import AndroidCamera
camera = AndroidCamera(camera_id='0')
print(camera.info())                 # только список камер
# Снимок выполняется только при явном вызове:
observation = camera.observe(output_path='/data/data/com.termux/files/home/aiden-test.jpg')
print(observation.to_dict())
```
Сначала Android должен выдать приложению необходимые разрешения. Команда `observe()` делает один снимок, не запускает фоновой съёмки.

## Датчики Android
```python
from eyes_universal.adapters.termux_sensors import TermuxSensors
sensors = TermuxSensors()
print(sensors.list_sensors())
# Один запрос показаний:
print(sensors.observe(count=1).to_dict())
```
Требуется совместимое приложение-компаньон Termux:API. Наличие CLI-команды само по себе не означает, что companion установлен и доступен.

## API
```sh
python -m eyes_universal.api
```
Открыть `http://127.0.0.1:8005/status` локально.

## Следующие адаптеры
- IP-камеры: явный адрес и доступ владельца, без сканирования чужих сетей.
- USB/serial: по протоколу конкретного прибора.
- Тепловизор, SDR, радар/mmWave, ультразвук: при наличии физического датчика и интерфейса.
- Гравиметрия: специализированный измерительный прибор.

Ограничения: смартфон не является гравитационной камерой; никакой адаптер не обещает видеть сквозь стены без соответствующего физического измерения. Доступ к датчикам не включается автоматически.
