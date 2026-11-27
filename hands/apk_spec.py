"""Declarative, validated AIDEN app specification DSL. No executable user code."""
import json
import re

MAX_COMPONENTS = 20
ALLOWED_TYPES = {"text", "input", "result", "button"}
ALLOWED_ACTIONS = {"show_text", "increment", "decrement", "reset", "save_note", "list_notes", "delete_last", "clear_notes"}
ID_RE = re.compile(r"^[a-z][a-z0-9_]{0,19}$")

def _string(value, field, limit=120, required=True):
    if not isinstance(value, str):
        raise ValueError(field + " должен быть строкой")
    value = value.strip()
    if required and not value:
        raise ValueError(field + " не может быть пустым")
    if len(value) > limit:
        raise ValueError(field + " слишком длинный")
    return value

def validate_spec(spec):
    if not isinstance(spec, dict) or set(spec) - {"title", "components"}:
        raise ValueError("spec должен содержать только title и components")
    title = _string(spec.get("title"), "title", 48)
    items = spec.get("components")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_COMPONENTS:
        raise ValueError("components должен содержать от 1 до 20 элементов")
    clean, seen = [], set()
    has_result = False
    input_ids = set()
    for i, item in enumerate(items):
        if not isinstance(item, dict) or set(item) - {"type", "id", "text", "hint", "action", "value"}:
            raise ValueError(f"Компонент {i}: неверная структура")
        kind, ident = item.get("type"), item.get("id")
        if kind not in ALLOWED_TYPES:
            raise ValueError(f"Компонент {i}: тип не разрешён")
        if not isinstance(ident, str) or not ID_RE.fullmatch(ident) or ident in seen:
            raise ValueError(f"Компонент {i}: неверный или повторный id")
        seen.add(ident)
        out = {"type": kind, "id": ident}
        if kind == "text":
            out["text"] = _string(item.get("text"), f"{ident}.text")
        elif kind == "input":
            out["hint"] = _string(item.get("hint", "Введите текст"), f"{ident}.hint", 80)
            input_ids.add(ident)
        elif kind == "result":
            out["text"] = _string(item.get("text", "Результат"), f"{ident}.text")
            has_result = True
        elif kind == "button":
            out["text"] = _string(item.get("text"), f"{ident}.text", 40)
            action = item.get("action")
            if action not in ALLOWED_ACTIONS:
                raise ValueError(f"{ident}: действие не разрешено")
            out["action"] = action
            if action == "show_text":
                out["value"] = _string(item.get("value"), f"{ident}.value", 120)
            elif action == "save_note":
                out["value"] = _string(item.get("value"), f"{ident}.value", 20)
        clean.append(out)
    if any(x["type"] == "button" for x in clean) and not has_result:
        raise ValueError("Для кнопок нужен хотя бы один компонент result")
    for item in clean:
        if item.get("action") == "save_note" and item.get("value") not in input_ids:
            raise ValueError(f"{item['id']}: save_note должен ссылаться на существующий input")
    return {"title": title, "components": clean}

def _j(value):
    return json.dumps(value, ensure_ascii=True)

def render_spec_source(package, spec):
    spec = validate_spec(spec)
    lines = [
        f"package {package};",
        "import android.app.Activity;",
        "import android.os.Bundle;",
        "import android.view.View;",
        "import android.widget.Button;",
        "import android.widget.EditText;",
        "import android.widget.LinearLayout;",
        "import android.widget.TextView;",
        "import android.content.ContentValues;",
        "import android.database.Cursor;",
        "import android.database.sqlite.SQLiteDatabase;",
        "import android.database.sqlite.SQLiteOpenHelper;",
        "public class MainActivity extends Activity implements View.OnClickListener {",
        " private TextView result; private int count = 0; private DBHelper db;",
    ]
    for item in spec["components"]:
        if item["type"] == "input":
            lines.append(f" private EditText v_{item['id']};")
    lines.extend([
        " public void onCreate(Bundle state) { super.onCreate(state); db = new DBHelper(this);",
        " LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setPadding(24,24,24,24);",
        f" TextView heading = new TextView(this); heading.setText({_j(spec['title'])}); heading.setTextSize(24); root.addView(heading);"
    ])
    for item in spec["components"]:
        kind, ident = item["type"], item["id"]
        if kind == "text":
            lines.append(f" TextView v_{ident} = new TextView(this); v_{ident}.setText({_j(item['text'])}); root.addView(v_{ident});")
        elif kind == "input":
            lines.append(f" v_{ident} = new EditText(this); v_{ident}.setHint({_j(item['hint'])}); root.addView(v_{ident});")
        elif kind == "result":
            lines.append(f" result = new TextView(this); result.setText({_j(item['text'])}); result.setTextSize(18); root.addView(result);")
        elif kind == "button":
            payload = item["action"] + ("|" + item.get("value", "") if item["action"] in {"show_text", "save_note"} else "")
            lines.append(f" Button v_{ident} = new Button(this); v_{ident}.setText({_j(item['text'])}); v_{ident}.setTag({_j(payload)}); v_{ident}.setOnClickListener(this); root.addView(v_{ident});")
    lines.extend([
        " setContentView(root); }",
        " public void onClick(View v) { String cmd = String.valueOf(v.getTag());",
        " if (cmd.startsWith(\"show_text|\")) { result.setText(cmd.substring(10)); return; }",
        " if (cmd.startsWith(\"save_note|\")) { saveNote(cmd.substring(10)); return; }",
        " if (cmd.equals(\"list_notes\")) { listNotes(); return; }",
        " if (cmd.equals(\"delete_last\")) { db.getWritableDatabase().delete(\"notes\", \"id = (SELECT MAX(id) FROM notes)\", null); listNotes(); return; }",
        " if (cmd.equals(\"clear_notes\")) { db.getWritableDatabase().delete(\"notes\", null, null); result.setText(\"Записи очищены\"); return; }",
        " if (cmd.equals(\"increment\")) count++; else if (cmd.equals(\"decrement\")) count--; else if (cmd.equals(\"reset\")) count = 0;",
        " result.setText(String.valueOf(count)); }",
        " private void saveNote(String inputId) { String value = \"\";",
    ])
    for item in spec["components"]:
        if item["type"] == "input":
            lines.append(f" if (inputId.equals({_j(item['id'])})) value = v_{item['id']}.getText().toString().trim();")
    lines.extend([
        " if (value.length() == 0) { result.setText(\"Сначала введи текст\"); return; }",
        " ContentValues row = new ContentValues(); row.put(\"body\", value);",
        " db.getWritableDatabase().insert(\"notes\", null, row);",
    ])
    for item in spec["components"]:
        if item["type"] == "input":
            lines.append(f" if (inputId.equals({_j(item['id'])})) v_{item['id']}.setText(\"\");")
    lines.extend([
        " result.setText(\"Сохранено в SQLite\"); }",
        " private void listNotes() { Cursor c = db.getReadableDatabase().rawQuery(\"SELECT body FROM notes ORDER BY id DESC\", null);",
        " StringBuilder out = new StringBuilder(); int n = 0; while (c.moveToNext()) { n++; out.append(n).append(\". \").append(c.getString(0)).append(\"\\n\"); } c.close();",
        " result.setText(n == 0 ? \"Список пуст\" : out.toString()); }",
        " @Override protected void onDestroy() { if (db != null) db.close(); super.onDestroy(); }",
        " private static class DBHelper extends SQLiteOpenHelper {",
        " DBHelper(android.content.Context c) { super(c, \"aiden_notes.db\", null, 1); }",
        " public void onCreate(SQLiteDatabase d) { d.execSQL(\"CREATE TABLE notes (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL, created_at INTEGER NOT NULL DEFAULT (strftime('%s','now')) )\"); }",
        " public void onUpgrade(SQLiteDatabase d, int oldVersion, int newVersion) { d.execSQL(\"CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, body TEXT NOT NULL, created_at INTEGER NOT NULL DEFAULT (strftime('%s','now')) )\"); }",
        " }",
        "}"
    ])
    return "\n".join(lines) + "\n"
