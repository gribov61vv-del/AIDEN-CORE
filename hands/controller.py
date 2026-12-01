"""AIDEN Hands: bounded local actions; no arbitrary shell execution."""
from __future__ import annotations

import os
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path

from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_ROOT = Path.home() / "AIDEN_FINAL_BUILD"
ROOT = RUNTIME_ROOT if (RUNTIME_ROOT / "wov").is_dir() else MODULE_ROOT
REPO_ROOT = Path.home() / "AIDEN-CORE"
MAX_READ = 12000

# Only fixed loopback services are probed. No caller-supplied URLs.
SERVICES = {
    "wov": "http://127.0.0.1:8000/ping",
    "pikachu": "http://127.0.0.1:8001/ping",
    "triad": "http://127.0.0.1:8002/ping",
    "aiden_llm": "http://127.0.0.1:8003/health",
}

# File reads are by ID, never by an arbitrary path from the caller.
DOCUMENTS = {
    "triad_readme": REPO_ROOT / "triad_engine" / "README.md",
    "autonomy_readme": ROOT / "autonomy" / "README.md",
    "identity": ROOT / "aiden" / "identity.txt",
    "continuation": REPO_ROOT / "TRIAD_CONTINUATION_2026-10-26.md",
}

PROJECTS = {
    "wov": ROOT / "wov",
    "pikachu": ROOT / "pikachu",
    "triad_engine": REPO_ROOT / "triad_engine",
    "symbiosis": ROOT / "symbiosis",
    "autonomy": ROOT / "autonomy",
    "hands": ROOT / "hands",
    "aiden": ROOT / "aiden",
}


def catalog():
    return {
        "status": "ok",
        "module": "AIDEN-HANDS",
        "version": "1.3",
        "execution": "allowlist_only",
        "external_api_keys": False,
        "actions": {
            "status": "Проверка локальных сервисов",
            "projects": "Список известных модулей проекта",
            "read_document": "Чтение документа по разрешённому ID",
            "torch": "Фонарик телефона (если Termux:API доступен)",
            "apk_init": "Создать Android-приложение из безопасного шаблона",
            "apk_init_spec": "Создать Android-приложение из проверенной JSON-спецификации",
            "apk_build": "Собрать, подписать и проверить APK",
            "apk_list": "Список локальных APK-проектов",
        },
        "blocked": ["arbitrary_shell", "arbitrary_url", "arbitrary_file_path", "remote_lan_control"],
    }


def _probe(url: str) -> dict:
    try:
        req = urllib.request.Request(url, method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as response:
            return {"status": "online", "http": response.status}
    except Exception as exc:
        return {"status": "offline", "error": str(exc)[:160]}


def system_status():
    return {
        "status": "ok",
        "services": {name: _probe(url) for name, url in SERVICES.items()},
        "torch_command": bool(shutil.which("termux-torch")),
        "termux_api_companion": "not_verified",
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }


def projects():
    return {
        "status": "ok",
        "modules": [{"name": name, "exists": path.is_dir()} for name, path in PROJECTS.items()],
    }


def read_document(doc_id: str):
    path = DOCUMENTS.get(str(doc_id))
    if path is None:
        return {"status": "error", "error": "document_id_not_allowed"}
    try:
        resolved = path.resolve()
        allowed_roots = (ROOT.resolve(), REPO_ROOT.resolve())
        if not any(root == resolved or root in resolved.parents for root in allowed_roots) or not resolved.is_file():
            return {"status": "error", "error": "document_unavailable"}
        data = resolved.read_text(encoding="utf-8", errors="replace")
        return {
            "status": "ok",
            "document_id": doc_id,
            "truncated": len(data) > MAX_READ,
            "content": data[:MAX_READ],
        }
    except OSError as exc:
        return {"status": "error", "error": str(exc)[:160]}


def torch(state: str):
    state = str(state).lower()
    if state not in ("on", "off"):
        return {"status": "error", "error": "state_must_be_on_or_off"}
    command = shutil.which("termux-torch")
    if not command:
        return {"status": "unavailable", "error": "termux-torch_not_installed"}
    try:
        result = subprocess.run(
            [command, state],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
            env={**os.environ, "TERM": "dumb"},
        )
        output = (result.stdout + "\n" + result.stderr).strip()[:500]
        if result.returncode != 0 or "not yet available" in output.lower():
            return {
                "status": "unavailable",
                "returncode": result.returncode,
                "details": output or "Termux:API companion app is unavailable",
            }
        return {"status": "ok", "torch": state, "details": output}
    except subprocess.TimeoutExpired:
        return {"status": "error", "error": "torch_command_timeout"}


def execute(action: str, params=None):
    params = params if isinstance(params, dict) else {}
    action = str(action).lower()
    if action == "status":
        return system_status()
    if action == "projects":
        return projects()
    if action == "read_document":
        return read_document(params.get("document_id", ""))
    if action == "torch":
        return torch(params.get("state", ""))
    if action in ("apk_init", "apk_init_spec", "apk_build", "apk_list"):
        try:
            from hands.apk_builder import init_project, build_project, list_projects
            if action == "apk_init":
                return init_project(params.get("project_id", ""), params.get("label"), params.get("template", "demo"))
            if action == "apk_init_spec":
                return init_project(params.get("project_id", ""), params.get("label"), "spec", params.get("spec"))
            if action == "apk_build":
                return build_project(params.get("project_id", ""))
            return {"status": "ok", "projects": list_projects()}
        except Exception as exc:
            return {"status": "error", "error": str(exc)[:1200]}
    return {"status": "error", "error": "action_not_allowed", "allowed": list(catalog()["actions"])}
