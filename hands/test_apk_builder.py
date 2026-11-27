import unittest
from hands.apk_templates import render_source, ALLOWED_TEMPLATES
from hands.apk_builder import valid_slug, render_manifest
from hands.apk_spec import validate_spec, render_spec_source

class APKTemplateTests(unittest.TestCase):
    def test_templates_are_allowlisted(self):
        self.assertEqual(set(ALLOWED_TEMPLATES), {"demo", "calculator", "counter", "spec", "control", "pikachu"})

    def test_calculator_has_four_operations(self):
        src = render_source("local.aiden.calc", "Калькулятор", "calculator")
        for op in ('"+"', '"-"', '"×"', '"÷"'):
            self.assertIn(op, src)
        self.assertIn("На ноль делить нельзя", src)
        self.assertIn("implements View.OnClickListener", src)

    def test_counter_has_controls(self):
        src = render_source("local.aiden.counter", "Счётчик", "counter")
        self.assertIn('plus.setText("+1")', src)
        self.assertIn('minus.setText("-1")', src)
        self.assertIn('reset.setText("Сброс")', src)

    def test_control_template_is_loopback_webview_only(self):
        src = render_source("local.aiden.control", "AIDEN Control", "control")
        self.assertIn("android.webkit.WebView", src)
        self.assertIn("http://127.0.0.1:8000/ui", src)
        self.assertIn("setJavaScriptEnabled(true)", src)
        self.assertIn("setAllowFileAccess(false)", src)
        manifest = render_manifest("local.aiden.control", "control")
        self.assertIn("android.permission.INTERNET", manifest)
        self.assertIn('android:usesCleartextTraffic="true"', manifest)
        self.assertNotIn("READ_EXTERNAL_STORAGE", manifest)
        self.assertNotIn("CAMERA", manifest)

    def test_pikachu_template_targets_local_pikachu_api(self):
        src = render_source("local.aiden.pikachu", "PIKACHU", "pikachu")
        self.assertIn("http://127.0.0.1:8001/ui", src)
        manifest = render_manifest("local.aiden.pikachu", "pikachu")
        self.assertIn("android.permission.INTERNET", manifest)
        self.assertIn('android:usesCleartextTraffic="true"', manifest)

    def test_unknown_template_rejected(self):
        with self.assertRaises(ValueError):
            render_source("local.aiden.bad", "Bad", "arbitrary")

    def test_invalid_project_id_rejected(self):
        with self.assertRaises(ValueError):
            valid_slug("../outside")

    def test_spec_renders_declarative_components(self):
        spec={"title":"Тест","components":[
          {"type":"text","id":"caption","text":"Привет"},
          {"type":"input","id":"entry","hint":"Ввод"},
          {"type":"result","id":"out","text":"Результат"},
          {"type":"button","id":"ok","text":"Готово","action":"show_text","value":"Отмечено"}]}
        source=render_spec_source("local.aiden.test",spec)
        self.assertIn("setHint(",source)
        self.assertIn("show_text|",source)
        self.assertIn("cmd.substring(10)",source)

    def test_sqlite_notes_actions_render(self):
        spec={"title":"Заметки","components":[
          {"type":"input","id":"note","hint":"Новая запись"},
          {"type":"result","id":"out","text":"Список"},
          {"type":"button","id":"save","text":"Сохранить","action":"save_note","value":"note"},
          {"type":"button","id":"list","text":"Показать","action":"list_notes"},
          {"type":"button","id":"del","text":"Удалить последнюю","action":"delete_last"},
          {"type":"button","id":"clear","text":"Очистить","action":"clear_notes"}]}
        src=render_spec_source("local.aiden.notes",spec)
        for token in ("SQLiteOpenHelper","CREATE TABLE notes","insert(\"notes\"","rawQuery","delete_last","clear_notes"):
            self.assertIn(token,src)

    def test_save_note_must_reference_input(self):
        with self.assertRaises(ValueError):
            validate_spec({"title":"Bad","components":[
              {"type":"result","id":"r","text":"x"},
              {"type":"button","id":"b","text":"Save","action":"save_note","value":"missing"}]})

    def test_spec_rejects_unknown_actions_and_fields(self):
        with self.assertRaises(ValueError):
            validate_spec({"title":"Bad","components":[
              {"type":"result","id":"r","text":"x"},
              {"type":"button","id":"b","text":"Run","action":"shell"}]})
        with self.assertRaises(ValueError):
            validate_spec({"title":"Bad","components":[],"java":"evil"})

if __name__ == "__main__":
    unittest.main()
