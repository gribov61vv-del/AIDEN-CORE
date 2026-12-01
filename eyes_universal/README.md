# AIDEN Eyes Universal

Модульная система сбора наблюдений из разных физических каналов. Каждый канал подключается отдельным адаптером; численные данные разных физических модальностей не смешиваются без валидированной модели.

## Android Sensor Companion

`hands/templates/aiden_sensors.java` — исходный шаблон нативного Android-компаньона. Он использует Android `SensorManager`, обнаруживает установленные в телефоне датчики и отдаёт каталог и последние показания через HTTP только на `127.0.0.1:8765`.

Сбор показаний активен, пока приложение открыто на переднем плане. При сворачивании приложения сенсоры отписываются; HTTP-мост доступен только в течение жизни Activity. Сеть наружу не открывается. Доступные датчики определяются самим Android и конкретной моделью телефона.

### Сборка APK на телефоне

```sh
cd ~/AIDEN-CORE
python -m hands.apk_builder init aiden_sensors --label "AIDEN Sensor Companion" --template sensors
python -m hands.apk_builder build aiden_sensors
```

APK: `~/storage/downloads/aiden_sensors.apk`.

### API

- `GET http://127.0.0.1:8765/status` — состояние компаньона.
- `GET http://127.0.0.1:8765/sensors` — каталог датчиков и последние показания.
- `GET http://127.0.0.1:8005/status` — состояние AIDEN Eyes и подключённого компаньона.
- `GET http://127.0.0.1:8005/sensors` — прокси наблюдения в формате `Observation`.

Termux:API остаётся резервным адаптером. Нативный компаньон не требует установки Termux:API из Google Play.

## Safety and limits

- No automatic camera capture.
- No network scanning.
- Sensor readings are sampled only while the companion Activity is foregrounded.
- The companion binds only to loopback (`127.0.0.1`).
- Sensor values are raw device readings, not calibrated scientific measurements.