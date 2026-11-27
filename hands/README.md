# AIDEN-HANDS

Локальный исполнительный слой для AIDEN.

## Команды в чате Айдена

- `Айден, проверь систему` — проверить WOV, Pikachu, TRIAD и локальную модель.
- `Айден, покажи проекты` — вывести известные модули.
- `Айден, прочитай документ triad_readme` — прочитать документ из разрешённого списка.
- `включи фонарик` / `выключи фонарик` — запросить управление фонариком Motorola.

## HTTP-интерфейс

- `GET http://127.0.0.1:8000/hands` — каталог возможностей и состояние локальных сервисов.
- `POST http://127.0.0.1:8000/hands/execute` — выполнить разрешённое действие.

Примеры тела запроса:

```json
{"action":"status"}
{"action":"projects"}
{"action":"read_document","params":{"document_id":"triad_readme"}}
{"action":"torch","params":{"state":"on"},"confirm":true}
```

## Ограничения

- Только фиксированный список действий; произвольный shell не исполняется.
- Нельзя передать произвольный URL или путь к файлу.
- HTTP-действия доступны только через loopback.
- Фонарик требует работающего приложения-компаньона Termux:API; наличие команды `termux-torch` само по себе этого не гарантирует.
- Для HTTP-вызова фонарика требуется явный флаг `confirm: true`; в чате команда распознаётся только по явному «включи/выключи фонарик».
- Внешние AI API и ключи не используются.

## Проверка

`python -m unittest hands.test_controller`

## APK Builder (локальная сборка Android)

`apk_builder.py` — отдельный allow-list модуль для создания и сборки простых Android-проектов непосредственно в Termux.

- `python hands/apk_builder.py init demo_app --label 'Demo App'` — создаёт шаблон в `$HOME/AIDEN_APPS/demo_app`.
- `python hands/apk_builder.py build demo_app` — компилирует Java, упаковывает ресурсы, подписывает APK и проверяет подпись.
- `python hands/apk_builder.py list` — показывает проекты.
- Готовый APK помещается в `$HOME/storage/downloads/` (общая папка Download при настроенном Termux storage).

Встроенные команды чата: «Айден, создай APK <id>», «Айден, собери APK <id>», «Айден, список APK».

Ограничения первой версии: Java Activity, базовые ресурсы и разрешённый шаблон; произвольные shell-команды не исполняются. Android SDK/Gradle-проект и сложные зависимости пока не поддерживаются. APK подписывается локальным debug-ключом AIDEN; для публикации в магазине нужен отдельный пользовательский release-ключ. Установка APK не выполняется автоматически.

### Built-in functional templates (APK Builder 1.1)

- `python hands/apk_builder.py init my_calc --label 'Калькулятор' --template calculator`
- `python hands/apk_builder.py init my_counter --label 'Счётчик' --template counter`
- `python hands/apk_builder.py build my_calc`

Chat commands:
- `Айден, создай приложение my_calc калькулятор`
- `Айден, создай приложение my_counter счётчик`
- `Айден, собери APK my_calc`

Calculator includes two numeric fields and +, −, ×, ÷ operations with divide-by-zero handling. Counter includes +1, −1 and reset. Only allow-listed templates are generated; caller-supplied Java or shell code is not executed. Every build is signed with the local AIDEN debug keystore and signature-verified before being reported as successful.

Automated template tests: `PYTHONPATH=$HOME/AIDEN_FINAL_BUILD python -m unittest hands.test_apk_builder -v`.

### Declarative app specification (APK Builder 1.2)

AIDEN can now generate an app from a validated JSON description. The DSL accepts only:
- text — static text;
- input — text-entry field;
- result — result/status text;
- button — button with one allow-listed action: show_text, increment, decrement, reset.

Limits: 20 UI components maximum; IDs must be short lowercase Latin identifiers; text fields have length limits; unknown fields, component types and actions are rejected. No Java, shell, URL, permission, network or arbitrary file directives are accepted. Apps request no extra Android permissions.

Example specification:
```json
{
  "title": "Мой список",
  "components": [
    {"type": "text", "id": "intro", "text": "Пример приложения"},
    {"type": "input", "id": "entry", "hint": "Введите задачу"},
    {"type": "result", "id": "output", "text": "Готово"},
    {"type": "button", "id": "done", "text": "Отметить", "action": "show_text", "value": "Задача отмечена"},
    {"type": "button", "id": "plus", "text": "+1", "action": "increment"},
    {"type": "button", "id": "reset", "text": "Сброс", "action": "reset"}
  ]
}
```

The local chat bridge accepts the command:
Айден, создай приложение по спецификации <id> <JSON>
Then build with: Айден, собери APK <id>.

The input control is currently visual only; it is not yet wired to persistent notes or a database. The DSL is an initial safe UI/action subset, not a general-purpose app language. APKs are debug-signed; installation is manual.

### SQLite persistence actions (APK Builder 1.3)

The declarative app DSL now supports persistent local notes using Android SQLite. Add one or more input controls, one result control, and buttons with these allow-listed actions:
- save_note — button value must be the id of an existing input control; saves its text to the local notes table and clears the input;
- list_notes — displays saved records, newest first;
- delete_last — removes the most recent record;
- clear_notes — removes all records.

Example:
```json
{
  "title": "AIDEN Заметки",
  "components": [
    {"type": "input", "id": "note", "hint": "Напиши заметку"},
    {"type": "result", "id": "output", "text": "Твои записи появятся здесь"},
    {"type": "button", "id": "save", "text": "Сохранить", "action": "save_note", "value": "note"},
    {"type": "button", "id": "show", "text": "Показать записи", "action": "list_notes"},
    {"type": "button", "id": "delete", "text": "Удалить последнюю", "action": "delete_last"},
    {"type": "button", "id": "clear", "text": "Очистить всё", "action": "clear_notes"}
  ]
}
```

SQLite database name: aiden_notes.db (private app storage). Data persists across app restarts and is removed by Android when the app is uninstalled or its app data is cleared. No storage permission is requested. Schema upgrades preserve existing rows; the builder still accepts only allow-listed actions and verifies generated source and manifest before compilation.


## Project memory / handoff

Перед продолжением разработки читать корневой `PROJECT_MEMORY.md`: там записаны подтверждённые результаты, ограничения, следующий шаг и правило обновления памяти после каждой завершённой задачи. Не считать автономные health-отчёты доказательством того, что история работ автоматически записана в Git.


### AIDEN Control — local Android interface (APK Builder control template)

Добавлен отдельный allow-listed шаблон `control` для Android-приложения-пульта.

- APK project ID: `aiden_control`; package: `local.aiden.aiden_control`.
- Native Activity opens Android WebView at the fixed address `http://127.0.0.1:8000/ui`.
- Web UI source in Git: `servers/wov/webui/index.html`; active copy served by WOV: `$HOME/AIDEN_FINAL_BUILD/wov/webui/index.html`.
- UI features: local WOV chat via POST `/aiden`; service dashboard via `/ping` and `/system`; autonomy status via `/autonomy`; allow-listed HANDS actions `status`, `projects`, `apk_list`; voice conversation via confirmed POST `/voice/conversation` (one-shot STT -> TRIAD/WOV -> TTS); flashlight actions require a confirmation dialog.
- Chat history is kept in this WebView's localStorage on the device; clearing chat deletes only this local history.
- Android permission profile: only `android.permission.INTERNET` (normal permission); no storage, camera, microphone, contacts or location permission. JavaScript/DOM storage are enabled for the local UI; file access is disabled.
- App does not start Termux or WOV by itself. Start the local stack in Termux with `bash $HOME/AIDEN_FINAL_BUILD/bin/START_ALL.sh`, then open AIDEN Control. The app cannot connect if WOV on port 8000 is stopped.
- No external AI API or API key is used. Chat is served by local WOV; current response metadata marks TinyLlama output experimental and not TRIAD-verified.
- APK is locally debug-signed; manual installation only. Do not describe the UI as tested on-device until user installs and checks it.

Build commands:
```sh
PYTHONPATH="$HOME/AIDEN_FINAL_BUILD" python -m hands.apk_builder init aiden_control --label 'AIDEN Control' --template control
PYTHONPATH="$HOME/AIDEN_FINAL_BUILD" python -m hands.apk_builder build aiden_control
```

Regression tests now include the fixed-loopback WebView template and manifest permissions.


### AIDEN Control native shell update (2026-11-08)

Шаблон `control` создаёт Android WebView-приложение с фиксированным WOV URL `http://127.0.0.1:8000/ui`. Native Activity сохраняет/восстанавливает состояние WebView, поддерживает системную кнопку Back для истории WebView, включает JavaScript/DOM storage, отключает file/content access. Внешние адреса не принимаются. Приложение не запускает Termux/WOV самостоятельно: локальный стек должен быть поднят отдельно.

Последняя проверенная сборка: `aiden_control.apk`, SHA-256 `f7699f7df157abdde51358df12df1cf219f5e1626eace45574d61a25340dc440`, 12 685 bytes; debug signature verified, only INTERNET permission. 14 tests passed. Установка и реальная проверка UI на устройстве отдельно не подтверждены.

### PIKACHU Android app (2026-11-10)

Build commands:
PYTHONPATH=$HOME/AIDEN-CORE python -m hands.apk_builder init pikachu --label PIKACHU --template pikachu
PYTHONPATH=$HOME/AIDEN-CORE python -m hands.apk_builder build pikachu

Package: local.aiden.pikachu; fixed local WebView URL: http://127.0.0.1:8001/ui.
The app uses the PIKACHU Flask API and requires the local stack running in Termux. It does not launch Termux itself.
Only INTERNET permission; no storage, microphone, camera or location permission.
Debug-signed APK; manual installation and device UI testing remain required.
