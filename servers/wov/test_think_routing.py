"""Evidence-first routing tests for WOV /think."""
from servers.wov import api as wov


def test_think_returns_exact_triad_calculation(monkeypatch):
    def fake_triad(path, payload=None, request_id=None):
        return {
            "request_id": request_id,
            "answer": "19*23 = 437",
            "calculation": {"exact": True, "result": 437},
            "memories": [],
            "trace": {"point_3_check": "passed"},
        }

    def no_model(*args, **kwargs):
        raise AssertionError("exact calculations must not call TinyLlama")

    monkeypatch.setattr(wov, "triad_request", fake_triad)
    monkeypatch.setattr(wov, "aiden_request", no_model)
    response = wov.app.test_client().post("/think", json={"message": "19*23"})
    body = response.get_json()

    assert response.status_code == 200
    assert body["engine"] == "TRIAD-exact"
    assert body["answer"] == "19*23 = 437"
    assert body["answer_verified"] is True


def test_think_returns_retrieved_memory_without_model(monkeypatch):
    def fake_triad(path, payload=None, request_id=None):
        return {
            "request_id": request_id,
            "answer": "Запись из локальной памяти.",
            "calculation": None,
            "memories": [{"score": 0.18, "content": "Запись"}],
            "trace": {"point_3_check": "passed"},
        }

    def no_model(*args, **kwargs):
        raise AssertionError("retrieved evidence must not be paraphrased")

    monkeypatch.setattr(wov, "triad_request", fake_triad)
    monkeypatch.setattr(wov, "aiden_request", no_model)
    response = wov.app.test_client().post(
        "/think", json={"message": "Объясни проектную запись"})
    body = response.get_json()

    assert response.status_code == 200
    assert body["engine"] == "TRIAD-evidence"
    assert body["answer"] == "Запись из локальной памяти."
    assert body["evidence_retrieved"] is True
    assert body["answer_verified"] is False


def test_think_skips_unverified_model_for_russian_without_evidence(monkeypatch):
    def fake_triad(path, payload=None, request_id=None):
        return {
            "request_id": request_id,
            "answer": "Нет надёжной опоры в локальной памяти.",
            "calculation": None,
            "memories": [],
            "trace": {"point_3_check": "caution"},
        }

    def no_model(*args, **kwargs):
        raise AssertionError("Russian model use requires explicit opt-in")

    monkeypatch.setattr(wov, "triad_request", fake_triad)
    monkeypatch.setattr(wov, "aiden_request", no_model)
    response = wov.app.test_client().post(
        "/think", json={"message": "Сколько дней в неделе?"})
    body = response.get_json()

    assert response.status_code == 200
    assert body["engine"] == "TRIAD-insufficient-evidence"
    assert body["answer_verified"] is False
    assert body["evidence_retrieved"] is False


def test_think_allows_explicit_experimental_model_opt_in(monkeypatch):
    def fake_triad(path, payload=None, request_id=None):
        return {
            "request_id": request_id,
            "answer": "Нет надёжной опоры.",
            "calculation": None,
            "memories": [],
            "trace": {"point_3_check": "caution"},
        }

    def fake_model(message, request_id=None):
        assert message == "Сколько дней в неделе?"
        return "Экспериментальный ответ.", {"predicted_n": 3}

    monkeypatch.setattr(wov, "triad_request", fake_triad)
    monkeypatch.setattr(wov, "aiden_request", fake_model)
    response = wov.app.test_client().post(
        "/think",
        json={"message": "Сколько дней в неделе?", "experimental_model": True},
    )
    body = response.get_json()

    assert response.status_code == 200
    assert body["engine"] == "TRIAD+TinyLlama-local"
    assert body["answer"] == "Экспериментальный ответ."
    assert body["answer_verified"] is False
