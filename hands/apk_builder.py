#!/usr/bin/env python3
"""AIDEN-HANDS APK Builder: local, allow-listed Android APK scaffolding/builds."""
from __future__ import annotations
import argparse, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from xml.sax.saxutils import escape
from hands.apk_templates import render_source, ALLOWED_TEMPLATES
from hands.apk_spec import validate_spec, render_spec_source
from pathlib import Path

HOME = Path.home()
APPS = HOME / "AIDEN_APPS"
OUT = HOME / "storage" / "downloads"
FRAMEWORK_RES = Path("/system/framework/framework-res.apk")
PREFIX = Path(os.environ.get("PREFIX", "/data/data/com.termux/files/usr"))
TOOLS = {name: shutil.which(name) for name in ("aapt2", "d8", "apksigner", "javac", "java", "keytool")}
KEYSTORE = HOME / ".config" / "aiden-apk" / "debug.keystore"
ALLOWED = re.compile(r"^[a-z][a-z0-9_]{1,30}$")

def run(args, cwd=None):
    p = subprocess.run([str(x) for x in args], cwd=str(cwd) if cwd else None,
                       text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=180)
    if p.returncode:
        raise RuntimeError(f"Команда завершилась с кодом {p.returncode}:\n{p.stdout[-5000:]}")
    return p.stdout.strip()

def check_environment():
    missing = [k for k, v in TOOLS.items() if not v]
    if missing:
        raise RuntimeError("Не установлены инструменты: " + ", ".join(missing))
    if not FRAMEWORK_RES.is_file():
        raise RuntimeError("Не найден Android framework-res.apk")
    return True

def valid_slug(slug):
    if not ALLOWED.fullmatch(slug):
        raise ValueError("ID проекта: латиница в нижнем регистре, цифры и _, 2–31 символ; первый символ — буква.")
    return slug

def render_manifest(package, template):
    internet = '    <uses-permission android:name="android.permission.INTERNET" />\n' if template in ("control", "pikachu", "sensors") else ""
    cleartext = ' android:usesCleartextTraffic="true"' if template in ("control", "pikachu") else ""
    return f'''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="{package}">
{internet}    <uses-sdk android:minSdkVersion="23" android:targetSdkVersion="28" />
    <application android:label="@string/app_name" android:theme="@android:style/Theme.Material.Light.NoActionBar"{cleartext}>
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
'''


def init_project(slug, label=None, template="demo", spec=None):
    valid_slug(slug)
    if template not in ALLOWED_TEMPLATES:
        raise ValueError("Неизвестный шаблон приложения")
    if template == "spec":
        spec = validate_spec(spec)
    elif spec is not None:
        raise ValueError("spec разрешён только для шаблона spec")
    root = APPS / slug
    if root.exists():
        raise FileExistsError(f"Проект уже существует: {root}")
    app_label = str(label or slug.replace("_", " ").title()).strip()
    if not app_label or len(app_label) > 48:
        raise ValueError("Название приложения должно содержать от 1 до 48 символов")
    xml_label = escape(app_label)
    package = "local.aiden." + slug
    java_dir = root / "src" / "local" / "aiden" / slug
    (java_dir).mkdir(parents=True)
    (root / "res" / "values").mkdir(parents=True)
    manifest_text = render_manifest(package, template)
    (root / "AndroidManifest.xml").write_text(manifest_text, encoding="utf-8")
    (root / "res" / "values" / "strings.xml").write_text(
        f'<resources><string name="app_name">{xml_label}</string></resources>\n', encoding="utf-8")
    source = render_spec_source(package, spec) if template == "spec" else render_source(package, app_label, template)
    (java_dir / "MainActivity.java").write_text(source, encoding="utf-8")
    config = {"id": slug, "package": package, "label": app_label, "template": template, "min_sdk": 23, "target_sdk": 28}
    if spec is not None:
        config["app_spec"] = spec
    (root / "aiden-app.json").write_text(json.dumps(
        config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "ok", "project": slug, "path": str(root), "package": package}

def ensure_keystore():
    KEYSTORE.parent.mkdir(parents=True, exist_ok=True)
    if not KEYSTORE.exists():
        run([TOOLS["keytool"], "-genkeypair", "-keystore", KEYSTORE,
             "-storepass", "android", "-keypass", "android", "-alias", "aiden",
             "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
             "-dname", "CN=AIDEN Local Build,O=AIDEN,C=UA"])
        KEYSTORE.chmod(0o600)

def build_project(slug):
    valid_slug(slug)
    check_environment()
    root = (APPS / slug).resolve()
    if root.parent != APPS.resolve() or not (root / "aiden-app.json").is_file():
        raise FileNotFoundError("Проект не найден в разрешённом каталоге AIDEN_APPS")
    cfg = json.loads((root / "aiden-app.json").read_text(encoding="utf-8"))
    package = "local.aiden." + slug
    if cfg.get("id") != slug or cfg.get("package") != package:
        raise ValueError("Манифест проекта не прошёл проверку идентификатора")
    if cfg.get("min_sdk") != 23 or cfg.get("target_sdk") != 28:
        raise ValueError("Параметры Android SDK не входят в разрешённый профиль")
    template = cfg.get("template")
    if template not in ALLOWED_TEMPLATES:
        raise ValueError("Шаблон проекта не разрешён")
    if template == "spec":
        expected_source = render_spec_source(package, validate_spec(cfg.get("app_spec")))
    else:
        if "app_spec" in cfg:
            raise ValueError("Спецификация не соответствует шаблону")
        expected_source = render_source(package, cfg.get("label", slug), template)
    expected_manifest = render_manifest(package, template)
    if (root / "AndroidManifest.xml").read_text(encoding="utf-8") != expected_manifest:
        raise ValueError("AndroidManifest изменён; сборка остановлена")
    expected_java = root / "src" / "local" / "aiden" / slug / "MainActivity.java"
    java_sources = sorted((root / "src").rglob("*.java"))
    if java_sources != [expected_java] or expected_java.read_text(encoding="utf-8") != expected_source:
        raise ValueError("Исходники отличаются от проверенного шаблона/спецификации")
    build = root / "build"
    if build.exists():
        shutil.rmtree(build)
    gen, classes, dexdir = build / "gen", build / "classes", build / "dex"
    gen.mkdir(parents=True); classes.mkdir(); dexdir.mkdir()
    compiled_res = build / "resources.zip"
    base_apk = build / "base.apk"
    run([TOOLS["aapt2"], "compile", "--dir", root / "res", "-o", compiled_res])
    run([TOOLS["aapt2"], "link", "-o", base_apk, "-I", FRAMEWORK_RES,
         "--manifest", root / "AndroidManifest.xml", "-R", compiled_res, "--auto-add-overlay",
         "--min-sdk-version", str(cfg.get("min_sdk", 23)),
         "--target-sdk-version", str(cfg.get("target_sdk", 28)),
         "--java", gen, "--version-code", "1", "--version-name", "1.0"])
    # Tiny compile-time Android API stubs: not packaged into DEX.
    stubs = build / "stubs"
    for rel, body in {
        "android/content/Context.java": "package android.content; public class Context {}",
        "android/os/Bundle.java": "package android.os; public class Bundle {}",
        "android/app/Activity.java": "package android.app; public class Activity extends android.content.Context { public void onCreate(android.os.Bundle b) {} protected void onDestroy() {} protected void onSaveInstanceState(android.os.Bundle b) {} public void onBackPressed() {} public void setContentView(android.view.View v) {} }",
        "android/view/View.java": "package android.view; public class View { public interface OnClickListener { void onClick(View v); } public void setOnClickListener(OnClickListener l) {} public void setTag(Object o) {} public Object getTag() { return null; } public void setId(int i) {} public int getId() { return 0; } }",
        "android/widget/TextView.java": "package android.widget; public class TextView extends android.view.View { public TextView(android.content.Context c) {} public void setText(CharSequence s) {} public void setTextSize(float s) {} public void setPadding(int a,int b,int c,int d) {} }",
        "android/widget/EditText.java": "package android.widget; public class EditText extends TextView { public EditText(android.content.Context c) { super(c); } public void setHint(CharSequence s) {} public void setText(CharSequence s) {} public void setInputType(int t) {} public Editable getText() { return new Editable(); } public static class Editable { public String toString() { return \"0\"; } } }",
        "android/widget/Button.java": "package android.widget; public class Button extends TextView { public Button(android.content.Context c) { super(c); } public void setOnClickListener(android.view.View.OnClickListener l) {} }",
        "android/widget/LinearLayout.java": "package android.widget; public class LinearLayout extends android.view.View { public static final int VERTICAL=1; public LinearLayout(android.content.Context c) {} public void setOrientation(int o) {} public void setPadding(int a,int b,int c,int d) {} public void addView(android.view.View v) {} }",
        "android/content/ContentValues.java": "package android.content; public class ContentValues { public void put(String k, String v) {} }",
        "android/database/Cursor.java": "package android.database; public interface Cursor { boolean moveToNext(); String getString(int i); void close(); }",
        "android/database/sqlite/SQLiteDatabase.java": "package android.database.sqlite; public class SQLiteDatabase { public interface CursorFactory {} public void execSQL(String s) {} public long insert(String t, String n, android.content.ContentValues v) { return 1L; } public int delete(String t, String w, String[] a) { return 0; } public android.database.Cursor rawQuery(String s, String[] a) { return null; } }",
        "android/database/sqlite/SQLiteOpenHelper.java": "package android.database.sqlite; public abstract class SQLiteOpenHelper { public SQLiteOpenHelper(android.content.Context c, String n, SQLiteDatabase.CursorFactory f, int v) {} public abstract void onCreate(SQLiteDatabase d); public abstract void onUpgrade(SQLiteDatabase d, int o, int n); public SQLiteDatabase getWritableDatabase() { return new SQLiteDatabase(); } public SQLiteDatabase getReadableDatabase() { return new SQLiteDatabase(); } public void close() {} }",
        "android/webkit/WebSettings.java": "package android.webkit; public class WebSettings { public void setJavaScriptEnabled(boolean v) {} public void setDomStorageEnabled(boolean v) {} public void setAllowFileAccess(boolean v) {} public void setAllowContentAccess(boolean v) {} }",
        "android/webkit/WebView.java": "package android.webkit; public class WebView extends android.view.View { public WebView(android.content.Context c) {} public WebSettings getSettings() { return new WebSettings(); } public void loadUrl(String url) {} public void loadDataWithBaseURL(String b,String d,String m,String e,String h) {} public void setWebViewClient(WebViewClient c) {} public boolean canGoBack() { return false; } public void goBack() {} public void saveState(android.os.Bundle b) {} public void restoreState(android.os.Bundle b) {} }",
        "android/webkit/WebResourceRequest.java": "package android.webkit; public interface WebResourceRequest { boolean isForMainFrame(); }",
        "android/webkit/WebResourceError.java": "package android.webkit; public abstract class WebResourceError {}",
        "android/webkit/WebViewClient.java": "package android.webkit; public class WebViewClient { public void onReceivedError(WebView v, WebResourceRequest r, WebResourceError e) {} }",
    }.items():
        p = stubs / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(body, encoding="utf-8")
    stub_classes = build / "stub_classes"; stub_classes.mkdir()
    stub_sources = [str(p) for p in stubs.rglob("*.java")]
    run([TOOLS["javac"], "-source", "8", "-target", "8", "-d", stub_classes, *stub_sources])
    compile_classpath = PREFIX / "share" / "java" / "android.jar" if template == "sensors" else stub_classes
    run([TOOLS["javac"], "-source", "8", "-target", "8", "-classpath", compile_classpath,
         "-d", classes, str(expected_java)])
    class_files = [str(p) for p in classes.rglob("*.class")]
    run([TOOLS["d8"], "--release", "--min-api", str(cfg.get("min_sdk", 23)),
         "--output", dexdir, *class_files])
    unsigned = build / "unsigned.apk"
    with zipfile.ZipFile(base_apk, "r") as srczip, zipfile.ZipFile(unsigned, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in srczip.infolist():
            dst.writestr(item, srczip.read(item.filename))
        dst.write(dexdir / "classes.dex", "classes.dex")
    ensure_keystore()
    OUT.mkdir(parents=True, exist_ok=True)
    apk = OUT / f"{slug}.apk"
    run([TOOLS["apksigner"], "sign", "--ks", KEYSTORE, "--ks-pass", "pass:android",
         "--key-pass", "pass:android", "--ks-key-alias", "aiden",
         "--out", apk, unsigned])
    verify = run([TOOLS["apksigner"], "verify", "--verbose", apk])
    with zipfile.ZipFile(apk) as z:
        names = z.namelist()
        if "AndroidManifest.xml" not in names or "classes.dex" not in names:
            raise RuntimeError("Проверка структуры APK не пройдена")
    return {"status": "ok", "project": slug, "apk": str(apk),
            "size_bytes": apk.stat().st_size, "sha256": __import__("hashlib").sha256(apk.read_bytes()).hexdigest(),
            "signature": "verified", "verify_output": verify[-1000:]}

def list_projects():
    APPS.mkdir(parents=True, exist_ok=True)
    return [{"id": p.name, "ready": (p / "aiden-app.json").is_file(),
             "apk_exists": (OUT / f"{p.name}.apk").is_file()}
            for p in sorted(APPS.iterdir()) if p.is_dir() and ALLOWED.fullmatch(p.name)]

def main():
    ap = argparse.ArgumentParser(description="AIDEN local Android APK builder")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("id"); p.add_argument("--label"); p.add_argument("--template", choices=ALLOWED_TEMPLATES, default="demo")
    p = sub.add_parser("build"); p.add_argument("id")
    sub.add_parser("list")
    args = ap.parse_args()
    try:
        if args.cmd == "init": result = init_project(args.id, args.label, args.template)
        elif args.cmd == "build": result = build_project(args.id)
        else: result = {"status": "ok", "projects": list_projects()}
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False, indent=2))
        sys.exit(1)

if __name__ == "__main__":
    main()
