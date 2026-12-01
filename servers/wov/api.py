from pathlib import Path
import os
import sys
import json
import re
import time
import uuid
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
from flask import Flask, request, jsonify

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import core

TRIAD_URL = "http://127.0.0.1:8002"
TRIAD_TIMEOUT = 4
AIDEN_URL = "http://127.0.0.1:8003"
AIDEN_TIMEOUT = 90

app = Flask(__name__)
app.json.ensure_ascii = False
app.json.mimetype = "application/json; charset=utf-8"

IDENTITY_FILE = BASE.parent / "aiden" / "identity.txt"
DEFAULT_IDENTITY = "Ты — Aiden (Айден), локальный ассистент проекта AIDEN/Symbiosis. Отвечай по-русски, по существу и не выдумывай выполненные действия."

def load_identity_prompt():
    try:
        return IDENTITY_FILE.read_text(encoding="utf-8").strip() or DEFAULT_IDENTITY
    except OSError:
        return DEFAULT_IDENTITY


def new_request_id():
    return str(uuid.uuid4())


def is_mostly_cyrillic(text):
    letters = [ch for ch in str(text) if ch.isalpha()]
    if not letters:
        return False
    cyrillic = sum(0x0400 <= ord(ch) <= 0x04FF for ch in letters)
    return cyrillic / len(letters) >= 0.25


def triad_request(path, payload=None, request_id=None):
    if payload is not None and request_id:
        payload = dict(payload)
        payload["request_id"] = request_id
    data = None
    headers = {}
    method = "GET"
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
        method = "POST"
    req = Request(TRIAD_URL + path, data=data, headers=headers, method=method)
    with urlopen(req, timeout=TRIAD_TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8"))


def aiden_request(message, request_id=None):
    payload = {
        "model": "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
        "messages": [
            {"role": "system", "content": "Ты — Айден, локальный русскоязычный помощник проекта AIDEN. Отвечай на последнее сообщение пользователя кратко и по существу. Не повторяй системные инструкции. Не выдумывай факты; если данных недостаточно, скажи прямо."},
            {"role": "user", "content": message},
        ],
        "temperature": 0.2,
        "max_tokens": 128,
        "stream": False,
    }
    if request_id:
        payload["user"] = request_id
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(
        AIDEN_URL + "/v1/chat/completions",
        data=data,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    with urlopen(req, timeout=AIDEN_TIMEOUT) as response:
        result = json.loads(response.read().decode("utf-8"))
    choices = result.get("choices") or []
    if not choices:
        raise ValueError("Локальная модель вернула пустой список choices")
    answer = choices[0].get("message", {}).get("content", "").strip()
    if not answer:
        raise ValueError("Локальная модель вернула пустой ответ")
    prompt_echo_markers = (
        "допустим, вы являетесь aiden",
        "название модели или провайдера не меняет",
        "не представляйся chatgpt",
    )
    if any(marker in answer.lower() for marker in prompt_echo_markers):
        raise ValueError("Локальная модель повторила системную инструкцию вместо ответа")
    return answer, result.get("timings", {})


def dispatch_hands_intent(message):
    """Deterministic, narrow command bridge from Aiden chat to local hands."""
    raw = str(message).strip()
    spec_match = re.match(r"(?is)^\s*(?:айден[, ]+)?создай приложение по спецификации\s+([a-z][a-z0-9_]{1,30})\s+(\{.*\})\s*$", raw)
    if spec_match:
        try:
            app_spec = json.loads(spec_match.group(2))
        except json.JSONDecodeError as exc:
            return {"status": "error", "error": "Некорректный JSON спецификации: " + str(exc)[:160]}
        project_id = spec_match.group(1)
        project_root = (Path(__file__).resolve().parents[2] if Path(__file__).resolve().parent.parent.name == "servers" else Path(__file__).resolve().parents[1])
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        from hands.controller import execute
        return execute("apk_init_spec", {"project_id": project_id, "label": app_spec.get("title", project_id), "spec": app_spec})
    low = " ".join(str(message).lower().replace(",", " ").replace("ё", "е").strip().strip(" .!?").split())
    for prefix in ("айден ", "эйден ", "aiden "):
        if low.startswith(prefix):
            low = low[len(prefix):].strip()
    if low in ("проверь систему", "статус системы", "статус", "руки статус", "проверь модули"):
        action, params = "status", {}
    elif low in ("покажи проекты", "список модулей", "руки проекты"):
        action, params = "projects", {}
    elif low.startswith("прочитай документ "):
        action, params = "read_document", {"document_id": low.split(" ", 2)[2].strip()}
    elif low in ("включи фонарик", "фонарик включить"):
        action, params = "torch", {"state": "on"}
    elif low in ("выключи фонарик", "фонарик выключить"):
        action, params = "torch", {"state": "off"}
    elif low.startswith("создай приложение "):
        parts = low.split()
        if len(parts) < 3:
            return None
        template_word = parts[3] if len(parts) > 3 else "demo"
        template_map = {"калькулятор": "calculator", "calculator": "calculator",
                        "счетчик": "counter", "счётчик": "counter", "counter": "counter",
                        "демо": "demo", "demo": "demo"}
        template = template_map.get(template_word, "demo")
        labels = {"calculator": "Калькулятор AIDEN", "counter": "Счётчик AIDEN", "demo": parts[2].replace("_", " ").title()}
        action, params = "apk_init", {"project_id": parts[2], "template": template, "label": labels[template]}
    elif low.startswith("создай проект apk "):
        action, params = "apk_init", {"project_id": low.split(" ", 3)[3].strip()}
    elif low.startswith("создай apk "):
        action, params = "apk_init", {"project_id": low.split(" ", 2)[2].strip()}
    elif low.startswith("собери apk "):
        action, params = "apk_build", {"project_id": low.split(" ", 2)[2].strip()}
    elif low in ("список apk", "покажи apk проекты", "apk проекты"):
        action, params = "apk_list", {}
    else:
        return None
    project_root = (Path(__file__).resolve().parents[2] if Path(__file__).resolve().parent.parent.name == "servers" else Path(__file__).resolve().parents[1])
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from hands.controller import execute
    return execute(action, params)


def hands_answer(result):
    state = result.get("status")
    if state == "ok":
        return "Готово. Локальное действие выполнено; результат приложен."
    if state == "unavailable":
        return "Команда распознана, но действие недоступно на устройстве. Подробности в результате."
    return "Команда обработана, но действие не выполнено. Подробности в результате."




@app.route("/ping")
def ping():
    try:
        triad = triad_request("/ping")
        return jsonify({
            "status": "ok",
            "service": "WOV-AIDEN-GATEWAY",
            "triad": "online",
            "memory_records": triad.get("memory_records"),
        })
    except (URLError, HTTPError, TimeoutError, ValueError) as exc:
        return jsonify({
            "status": "degraded",
            "service": "WOV-AIDEN-GATEWAY",
            "triad": "offline",
            "error": str(exc),
        }), 503


@app.route("/ask", methods=["GET", "POST"])
def ask():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        q = str(data.get("message", data.get("q", "")))
    else:
        q = request.args.get("q", "")

    if not q.strip():
        return jsonify({"error": "Пустой запрос", "engine": "TRIAD-local"}), 400

    request_id = new_request_id()
    try:
        result = triad_request("/ask", {"q": q}, request_id=request_id)
        if result.get("request_id") != request_id:
            raise ValueError("TRIAD request_id mismatch")
        return jsonify({
            "request_id": request_id,
            "answer": result.get("answer", "TRIAD вернул пустой ответ"),
            "engine": "TRIAD-local",
            "triad": result,
        })
    except (URLError, HTTPError, TimeoutError, ValueError) as exc:
        return jsonify({
            "error": "Локальный TRIAD недоступен; фиктивный ответ не подставлен.",
            "details": str(exc),
            "engine": "WOV-CORE",
        }), 503


@app.route("/think", methods=["GET", "POST"])
def think():
    allow_experimental_model = False
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        q = str(data.get("message", data.get("q", "")))
        allow_experimental_model = data.get("experimental_model") is True
    else:
        q = request.args.get("q", "")
        allow_experimental_model = request.args.get("experimental_model", "").lower() == "true"

    if not q.strip():
        return jsonify({"error": "Пустой запрос", "engine": "TRIAD+TinyLlama"}), 400

    request_id = new_request_id()
    try:
        triad = triad_request("/ask", {"q": q.strip()}, request_id=request_id)
        if triad.get("request_id") != request_id:
            raise ValueError("TRIAD request_id mismatch")
        calculation = triad.get("calculation") or {}
        if calculation.get("exact") is True:
            return jsonify({
                "status": "ok",
                "request_id": request_id,
                "answer": triad.get("answer", str(calculation.get("result"))),
                "engine": "TRIAD-exact",
                "triad": triad,
                "experimental": False,
                "answer_verified": True,
                "model_skipped": "TRIAD returned an exact calculation.",
            })
        # Preserve TRIAD evidence verbatim when lexical retrieval found a
        # reasonably relevant record. A small model must not paraphrase or
        # distort source records and their uncertainty labels.
        memories = triad.get("memories") or []
        top_score = 0.0
        if memories:
            try:
                top_score = float(memories[0].get("score", 0.0))
            except (TypeError, ValueError, AttributeError):
                top_score = 0.0
        if memories and top_score >= 0.14:
            return jsonify({
                "status": "ok",
                "request_id": request_id,
                "answer": triad.get("answer", ""),
                "engine": "TRIAD-evidence",
                "triad": triad,
                "experimental": False,
                "answer_verified": False,
                "evidence_retrieved": True,
                "model_skipped": "Relevant local records are returned unchanged; no semantic verification is claimed.",
            })

        # TinyLlama has not passed Russian-language quality checks. Keep
        # Russian general questions evidence-first by default; an explicit
        # request flag is required to test the experimental model anyway.
        if is_mostly_cyrillic(q.strip()) and not allow_experimental_model:
            return jsonify({
                "status": "ok",
                "request_id": request_id,
                "answer": triad.get("answer", ""),
                "engine": "TRIAD-insufficient-evidence",
                "triad": triad,
                "experimental": False,
                "answer_verified": False,
                "evidence_retrieved": False,
                "model_skipped": "Russian TinyLlama output is not reliable yet; set experimental_model=true to opt in to an unverified test.",
            })

        # For other general questions, or an explicit experimental opt-in,
        # ask the model directly rather than burying the question in memory text.
        answer, timings = aiden_request(q.strip()[:600], request_id=request_id)
        model_fallback = None
        engine = "TRIAD+TinyLlama-local"
        if not is_mostly_cyrillic(answer):
            answer = triad.get("answer") or "TinyLlama вернула ответ не на русском; исходный ответ TRIAD отсутствует."
            engine = "TRIAD-fallback"
            model_fallback = "TinyLlama ответила не по-русски; возвращён исходный результат TRIAD."
        return jsonify({
            "status": "ok",
            "request_id": request_id,
            "answer": answer,
            "engine": engine,
            "triad": triad,
            "experimental": True,
            "answer_verified": False,
            "model_fallback": model_fallback,
            "timings": timings,
        })
    except (URLError, HTTPError, TimeoutError, ValueError, KeyError) as exc:
        return jsonify({
            "status": "error",
            "error": "Составной запрос TRIAD + Aiden не выполнен.",
            "details": str(exc)[:240],
            "engine": "TRIAD+TinyLlama-local",
        }), 503


@app.route("/aiden", methods=["GET", "POST"])
def aiden_chat():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        q = str(data.get("message", data.get("q", "")))
    else:
        q = request.args.get("q", "")

    if not q.strip():
        return jsonify({"error": "Пустой запрос", "engine": "TinyLlama-local"}), 400

    hands_result = dispatch_hands_intent(q)
    if hands_result is not None:
        return jsonify({
            "status": hands_result.get("status", "error"),
            "answer": hands_answer(hands_result),
            "engine": "AIDEN-HANDS-local",
            "hands": hands_result,
            "verified_by_triad": False,
        })

    request_id = new_request_id()
    try:
        answer, timings = aiden_request(q.strip(), request_id=request_id)
        return jsonify({
            "status": "ok",
            "request_id": request_id,
            "answer": answer,
            "engine": "TinyLlama-local",
            "experimental": True,
            "verified_by_triad": False,
            "timings": timings,
        })
    except (URLError, HTTPError, TimeoutError, ValueError, KeyError) as exc:
        return jsonify({
            "status": "error",
            "error": "Локальная модель Aiden недоступна или вернула некорректный ответ.",
            "details": str(exc)[:240],
            "engine": "TinyLlama-local",
        }), 503


def probe_service(url):
    try:
        req = Request(url, method="GET")
        with urlopen(req, timeout=1.5) as response:
            return {"status": "online", "http": response.status}
    except Exception as exc:
        return {"status": "offline", "error": str(exc)[:160]}


def heartbeat_status(path):
    item = Path(path)
    if not item.exists():
        return {"status": "missing"}
    age = max(0.0, time.time() - item.stat().st_mtime)
    return {
        "status": "online" if age <= 30 else "stale",
        "age_seconds": round(age, 1),
    }


@app.route("/system")
def system_status():
    root = Path.home() / "AIDEN_FINAL_BUILD" / "symbiosis"
    services = {
        "triad": probe_service(TRIAD_URL + "/ping"),
        "pikachu": probe_service("http://127.0.0.1:8001/ping"),
        "aiden_llm": probe_service(AIDEN_URL + "/health"),
    }
    workers = {
        "aiden": heartbeat_status(root / "aiden.heartbeat"),
        "bug_core": heartbeat_status(root / "bug_core.heartbeat"),
        "bug_transformer": heartbeat_status(root / "bug_transformer.heartbeat"),
        "support": heartbeat_status(root / "support.heartbeat"),
    }
    local_state = {}
    state_file = root / "aiden_state.json"
    if state_file.exists():
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
            local_state = {
                "mode": state.get("mode"),
                "api": state.get("api"),
                "api_key_configured": bool(state.get("api_key")),
                "model_exists": Path(state.get("model", "")).is_file(),
                "engine_exists": Path(state.get("engine", "")).is_file(),
            }
        except Exception as exc:
            local_state = {"error": str(exc)[:160]}

    # Report live inference reachability separately from the configured-mode flag.
    local_state["api_health"] = probe_service(AIDEN_URL + "/health")

    all_statuses = [v["status"] for v in services.values()] + [v["status"] for v in workers.values()]
    overall = "ok" if all(s == "online" for s in all_statuses) else "degraded"
    return jsonify({
        "status": overall,
        "gateway": "WOV-AIDEN",
        "services": services,
        "symbiosis_workers": workers,
        "local_inference": local_state,
    })


@app.route("/autonomy")
def autonomy_status():
    root = Path.home() / "AIDEN_FINAL_BUILD"
    state = {}
    report = {}
    for key, path in (
        ("worker", root / "autonomy" / "state.json"),
        ("report", root / "autonomy" / "latest_report.json"),
    ):
        try:
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                if key == "worker":
                    state = data
                else:
                    report = data
        except Exception as exc:
            if key == "worker":
                state = {"status": "error", "error": str(exc)[:160]}
            else:
                report = {"error": str(exc)[:160]}
    return jsonify({
        "status": "ok" if state.get("status") == "running" else "degraded",
        "worker": state,
        "latest_report": report,
    })


@app.route("/hands", methods=["GET"])
def hands_catalog():
    project_root = (Path(__file__).resolve().parents[2] if Path(__file__).resolve().parent.parent.name == "servers" else Path(__file__).resolve().parents[1])
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from hands.controller import catalog, system_status
    return jsonify({"catalog": catalog(), "device": system_status()})


@app.route("/hands/execute", methods=["POST"])
def hands_execute():
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"status": "denied", "error": "loopback_only"}), 403
    data = request.get_json(silent=True) or {}
    action = str(data.get("action", "")).lower()
    params = data.get("params", {})
    if not isinstance(params, dict):
        return jsonify({"status": "error", "error": "params_must_be_object"}), 400
    if action == "torch" and data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required", "action": "torch"}), 409
    project_root = (Path(__file__).resolve().parents[2] if Path(__file__).resolve().parent.parent.name == "servers" else Path(__file__).resolve().parents[1])
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    from hands.controller import execute
    result = execute(action, params)
    code = 200 if result.get("status") in ("ok", "unavailable") else 400
    return jsonify(result), code


@app.route("/ui")
def ui():
    return (BASE / "webui" / "index.html").read_text(encoding="utf-8")


@app.route("/quote", methods=["GET", "POST"])
def quote():
    data = request.get_json(silent=True) or {} if request.method == "POST" else {}
    items = data.get("items", [])
    if not isinstance(items, list):
        return {"error": "items должен быть списком"}, 400
    result = []
    materials = 0.0
    labor = 0.0
    for item in items:
        name = str(item.get("name", "Работа"))
        qty = float(item.get("qty", 1))
        material_price = float(item.get("material_price", 0))
        labor_price = float(item.get("labor_price", 0))
        material_sum = qty * material_price
        labor_sum = qty * labor_price
        materials += material_sum
        labor += labor_sum
        result.append({
            "name": name,
            "qty": qty,
            "material": round(material_sum, 2),
            "labor": round(labor_sum, 2),
            "total": round(material_sum + labor_sum, 2),
        })
    return {
        "status": "ok",
        "service": "AIDEN WOV QUOTE",
        "items": result,
        "materials": round(materials, 2),
        "labor": round(labor, 2),
        "total": round(materials + labor, 2),
        "currency": data.get("currency", "UAH"),
    }




# AIDEN VOICE GATEWAY proxy (local loopback only)
VOICE_URL = "http://127.0.0.1:8004"

def voice_gateway_request(path, payload=None):
    from urllib.request import Request, urlopen
    from urllib.error import URLError, HTTPError
    import json as _json
    data = None
    headers = {}
    method = "GET"
    if payload is not None:
        data = _json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"
        method = "POST"
    req = Request(VOICE_URL + path, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=15) as response:
            return _json.loads(response.read().decode("utf-8")), response.status
    except (URLError, HTTPError, TimeoutError, ValueError) as exc:
        return {"status": "unavailable", "error": str(exc)[:200]}, 503


@app.get("/voice/status")
def voice_status():
    result, code = voice_gateway_request("/status")
    return jsonify(result), code


@app.get("/voice/providers")
def voice_providers():
    result, code = voice_gateway_request("/providers")
    return jsonify(result), code


@app.post("/voice/dial")
def voice_dial():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Открытие номеронабирателя требует явного подтверждения пользователя."}), 409
    result, code = voice_gateway_request("/dial", data)
    return jsonify(result), code


@app.post("/voice/call")
def voice_call():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Для исходящего вызова требуется явное подтверждение пользователя."}), 409
    result, code = voice_gateway_request("/call", data)
    return jsonify(result), code


@app.post("/voice/speech-to-text")
def voice_speech_to_text():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Запуск микрофона требует явного действия пользователя."}), 409
    result, code = voice_gateway_request("/speech-to-text", data)
    return jsonify(result), code


@app.post("/voice/text-to-speech")
def voice_text_to_speech():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Воспроизведение речи требует явного действия пользователя."}), 409
    result, code = voice_gateway_request("/text-to-speech", data)
    return jsonify(result), code


@app.post("/voice/conversation")
def voice_conversation():
    data = request.get_json(silent=True) or {}
    if data.get("confirm") is not True:
        return jsonify({"status": "confirmation_required",
                        "message": "Голосовой диалог запускает микрофон и воспроизведение ответа; требуется явное подтверждение."}), 409

    heard, code = voice_gateway_request("/speech-to-text", {"confirm": True})
    if code != 200 or heard.get("status") != "ok":
        return jsonify({"status": "speech_input_failed", "speech": heard}), code
    message = str(heard.get("text", "")).strip()
    if not message:
        return jsonify({"status": "speech_input_empty", "speech": heard}), 422

    result = app.test_client().post("/think", json={"message": message})
    if result.status_code != 200:
        return jsonify({"status": "thinking_failed", "details": result.get_json(silent=True)}), 503
    thought = result.get_json(silent=True) or {}
    answer = str(thought.get("answer", "")).strip()
    if not answer:
        return jsonify({"status": "empty_answer", "thinking": thought}), 502

    spoken, speech_code = voice_gateway_request("/text-to-speech", {"confirm": True, "text": answer})
    if speech_code != 200 or spoken.get("status") != "ok":
        return jsonify({"status": "speech_output_failed", "answer": answer,
                        "thinking": thought, "speech": spoken}), speech_code
    return jsonify({"status": "ok", "heard": message, "answer": answer,
                    "engine": thought.get("engine"), "speech": spoken}), 200


if __name__ == "__main__":
    app.run(host=os.environ.get("AIDEN_BIND_HOST", "127.0.0.1"), port=8000)
