"""Safe built-in Android app templates for AIDEN APK Builder."""
import json
from pathlib import Path
ALLOWED_TEMPLATES = ("demo", "calculator", "counter", "spec", "control", "pikachu", "sensors")

def render_source(package: str, label: str, template: str) -> str:
    if template not in ALLOWED_TEMPLATES:
        raise ValueError("template_not_allowed")
    if template == "sensors":
        source = Path(__file__).resolve().parent / "templates" / "aiden_sensors.java"
        return source.read_text(encoding="utf-8").replace("PACKAGE_NAME", package)
    if template in ("control", "pikachu"):
        return """package PACKAGE_NAME;
import android.app.Activity;
import android.os.Bundle;
import android.webkit.WebView;
import android.webkit.WebSettings;
import android.webkit.WebViewClient;
public class MainActivity extends Activity {
    private WebView web;
    private static final String HOME_URL = "http://127.0.0.1:PORT/ui";
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        web.setWebViewClient(new WebViewClient());
        setContentView(web);
        if (state == null) web.loadUrl(HOME_URL);
        else web.restoreState(state);
    }
    @Override protected void onSaveInstanceState(Bundle state) {
        if (web != null) web.saveState(state);
        super.onSaveInstanceState(state);
    }
    @Override public void onBackPressed() {
        if (web != null && web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
""".replace("PACKAGE_NAME", package).replace("PORT", "8001" if template == "pikachu" else "8000")
    if template == "calculator":
        return """package PACKAGE_NAME;
import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;
public class MainActivity extends Activity implements View.OnClickListener {
    private EditText first, second;
    private TextView result;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(24, 24, 24, 24);
        TextView title = new TextView(this);
        title.setText("Калькулятор AIDEN");
        title.setTextSize(24);
        root.addView(title);
        first = new EditText(this);
        first.setHint("Первое число");
        first.setInputType(8194);
        root.addView(first);
        second = new EditText(this);
        second.setHint("Второе число");
        second.setInputType(8194);
        root.addView(second);
        result = new TextView(this);
        result.setText("Результат появится здесь");
        result.setTextSize(20);
        root.addView(result);
        String[] ops = new String[] {"+", "-", "×", "÷"};
        for (String op : ops) {
            Button button = new Button(this);
            button.setText(op);
            button.setTag(op);
            button.setOnClickListener(this);
            root.addView(button);
        }
        setContentView(root);
    }
    @Override public void onClick(View v) {
        String op = String.valueOf(v.getTag());
        try {
            double a = Double.parseDouble(first.getText().toString().replace(',', '.'));
            double b = Double.parseDouble(second.getText().toString().replace(',', '.'));
            double value;
            if (op.equals("+")) value = a + b;
            else if (op.equals("-")) value = a - b;
            else if (op.equals("×")) value = a * b;
            else {
                if (b == 0) { result.setText("На ноль делить нельзя"); return; }
                value = a / b;
            }
            result.setText("Результат: " + value);
        } catch (Exception e) {
            result.setText("Введите два числа");
        }
    }
}
""".replace("PACKAGE_NAME", package)
    if template == "counter":
        return """package PACKAGE_NAME;
import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
public class MainActivity extends Activity implements View.OnClickListener {
    private int count = 0;
    private TextView value;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        value = new TextView(this);
        value.setTextSize(32);
        value.setText("0");
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(24, 24, 24, 24);
        root.addView(value);
        Button plus = new Button(this); plus.setText("+1"); plus.setId(1); plus.setOnClickListener(this); root.addView(plus);
        Button minus = new Button(this); minus.setText("-1"); minus.setId(2); minus.setOnClickListener(this); root.addView(minus);
        Button reset = new Button(this); reset.setText("Сброс"); reset.setId(3); reset.setOnClickListener(this); root.addView(reset);
        setContentView(root);
    }
    @Override public void onClick(View v) {
        if (v.getId() == 1) count++;
        else if (v.getId() == 2) count--;
        else if (v.getId() == 3) count = 0;
        value.setText(String.valueOf(count));
    }
}
""".replace("PACKAGE_NAME", package)
    return """package PACKAGE_NAME;
import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;
public class MainActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView view = new TextView(this);
        view.setText(LABEL_TEXT + " — Создано локальным AIDEN APK Builder");
        view.setTextSize(22);
        view.setPadding(32, 48, 32, 48);
        setContentView(view);
    }
}
""".replace("PACKAGE_NAME", package).replace("LABEL_TEXT", json.dumps(label, ensure_ascii=False))
