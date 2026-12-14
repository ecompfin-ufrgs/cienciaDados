"""Testes do bl/api/app.py (T-15, T-16, T-17, FR-API-04 e a página do frontend)."""

from __future__ import annotations

import time

import numpy as np
import pytest

from bl.api.app import create_app
from bl.domain.parameters import ModelParameters
from bl.domain.views import AbsoluteView
from bl.services.portfolio_builder import build_portfolio, load_snapshot

ESCOLHA = ["CCCC3", "AAAA3", "DDDD3"]
ABS_D = AbsoluteView(0.15, "DDDD3").to_dict()


@pytest.fixture
def client(snapshot_path):
    return create_app(snapshot_path).test_client()


@pytest.fixture
def client_sem_snapshot(tmp_path):
    return create_app(tmp_path / "nao_existe.json").test_client()


def check_error(resp, status: int, code: str) -> str:
    """Confere status, formato {"error": {"code", "message"}} e código; devolve a mensagem."""
    body = resp.get_json()
    assert resp.status_code == status, body
    assert set(body) == {"error"} and set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    return body["error"]["message"]


def test_health(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200 and resp.get_json() == {"status": "ok"}


def test_assets(client):
    body = client.get("/api/assets").get_json()
    assert body["tickers"] == ["AAAA3", "BBBB4", "CCCC3", "DDDD3", "EEEE3"]
    assert body["data_as_of"] == "2026-11-30"
    assert body["provenance"]["prices"]["source"] == "teste"


def test_t16_carteira(client, snapshot_path):
    inicio = time.perf_counter()
    resp = client.post("/api/portfolio", json={"tickers": ESCOLHA, "views": [ABS_D], "name": "BL teste"})
    segundos = time.perf_counter() - inicio
    body = resp.get_json()
    assert resp.status_code == 200
    assert body["data_as_of"] == "2026-11-30"
    carteira = body["portfolio"]
    assert list(carteira["weights"]) == ESCOLHA  # na ordem pedida
    assert carteira["parameters"] == {"tau": 0.05, "delta": 2.5, "max_weight": 0.5}
    assert carteira["views"] == [ABS_D] and carteira["name"] == "BL teste"
    assert set(body["metrics"]) == {"bl", "market"}
    assert list(body["expected_returns"]["mu"]) == ESCOLHA

    # o mesmo resultado do services
    esperado = build_portfolio(load_snapshot(snapshot_path), ESCOLHA, [AbsoluteView(0.15, "DDDD3")],
                               ModelParameters(), "x")
    assert np.allclose(list(carteira["weights"].values()), esperado.weights.to_numpy())
    assert segundos < 2  # T-17


def test_carteira_sem_views_e_sem_limite_e_a_de_mercado(client):
    body = client.post("/api/portfolio", json={"tickers": ESCOLHA, "max_weight": 1.0, "tau": 0.025}).get_json()
    assert body["portfolio"]["parameters"] == {"tau": 0.025, "delta": 2.5, "max_weight": 1.0}
    assert body["portfolio"]["name"] == "BL - 11/2026" and body["portfolio"]["views"] == []
    assert np.allclose(list(body["portfolio"]["weights"].values()), list(body["market_weights"].values()), atol=1e-4)


@pytest.mark.parametrize("pedido, code", [
    (["AAAA3"], "INVALID_REQUEST"),
    ({"views": []}, "INVALID_REQUEST"),
    ({"tickers": []}, "INVALID_REQUEST"),
    ({"tickers": ["AAAA3", "ZZZZ3"]}, "INVALID_REQUEST"),
    ({"tickers": ["AAAA3", "AAAA3"]}, "INVALID_REQUEST"),
    ({"tickers": ESCOLHA, "name": 5}, "INVALID_REQUEST"),
    ({"tickers": ESCOLHA, "views": ABS_D}, "INVALID_VIEW"),
    ({"tickers": ESCOLHA, "views": [{"type": "absolute", "asset": "DDDD3"}]}, "INVALID_VIEW"),
    ({"tickers": ESCOLHA, "views": [{"type": "absolute", "expected_return": 0.1}]}, "INVALID_VIEW"),
    ({"tickers": ESCOLHA, "views": [{"type": "x", "expected_return": 0.1}]}, "INVALID_VIEW"),
    ({"tickers": ESCOLHA, "views": [AbsoluteView(0.1, "BBBB4").to_dict()]}, "INVALID_VIEW"),
    ({"tickers": ESCOLHA, "views": [ABS_D, ABS_D]}, "INVALID_VIEW"),
    ({"tickers": ESCOLHA, "tau": "abc"}, "INVALID_PARAMETERS"),
    ({"tickers": ESCOLHA, "tau": True}, "INVALID_PARAMETERS"),
    ({"tickers": ESCOLHA, "tau": 0}, "INVALID_PARAMETERS"),
    ({"tickers": ESCOLHA, "max_weight": 1.5}, "INVALID_PARAMETERS"),
    ({"tickers": ESCOLHA, "max_weight": 0.2}, "INFEASIBLE_OPTIMIZATION"),
])
def test_pedido_invalido(client, pedido, code):
    msg = check_error(client.post("/api/portfolio", json=pedido), 400, code)
    assert msg and "Traceback" not in msg


def test_erros_do_flask(client):
    check_error(client.get("/api/nao-existe"), 404, "NOT_FOUND")
    check_error(client.get("/api/portfolio"), 405, "METHOD_NOT_ALLOWED")
    check_error(client.post("/api/portfolio", data="tickers=AAAA3"), 415, "UNSUPPORTED_MEDIA_TYPE")
    check_error(client.post("/api/portfolio", data="{tickers:", content_type="application/json"), 400, "INVALID_REQUEST")


def test_pagina_do_frontend(client):
    resp = client.get("/")
    assert resp.status_code == 200 and resp.mimetype == "text/html"
    assert 'fetch("/api/assets")' in resp.get_data(as_text=True)  # a página só usa a API


def test_pagina_sem_arquivo(snapshot_path, tmp_path):
    client = create_app(snapshot_path, frontend_dir=tmp_path).test_client()
    check_error(client.get("/"), 404, "NOT_FOUND")


def test_t15_sem_snapshot(client_sem_snapshot):
    msg = check_error(client_sem_snapshot.get("/api/assets"), 503, "SNAPSHOT_UNAVAILABLE")
    assert "indisponível" in msg
    check_error(client_sem_snapshot.post("/api/portfolio", json={"tickers": ESCOLHA}), 503, "SNAPSHOT_UNAVAILABLE")
    assert client_sem_snapshot.get("/api/health").status_code == 200  # o servidor continua no ar


def test_bug_vira_500_sem_detalhes(snapshot_path):
    app = create_app(snapshot_path)

    @app.get("/api/bug")
    def bug():
        raise RuntimeError("detalhe interno")

    msg = check_error(app.test_client().get("/api/bug"), 500, "INTERNAL_ERROR")
    assert "detalhe interno" not in msg


def test_api_nao_importa_data_nem_study():
    """O servidor só importa services e domain (project.md §3)."""
    import ast
    from pathlib import Path

    import bl.api.app as module

    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert not any(m.startswith(("bl.data", "bl.study")) for m in imported)
