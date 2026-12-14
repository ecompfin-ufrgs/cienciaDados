"""API em Flask: o frontend pede por HTTP e recebe JSON (A-11).

Rotas:
    GET  /               página do frontend (frontend/index.html), que usa as rotas abaixo
    GET  /api/health     o servidor está no ar
    GET  /api/assets     catálogo: ativos do snapshot, data dos dados e origem (FR-API-01)
    POST /api/portfolio  carteira BL dos ativos, views e parâmetros recebidos (FR-API-02)

Erros (FR-API-04): sempre {"error": {"code", "message"}}, com mensagem em português (RNF-09).
    400 INVALID_REQUEST, INVALID_VIEW, INVALID_PARAMETERS, INFEASIBLE_OPTIMIZATION
    404 NOT_FOUND, 405 METHOD_NOT_ALLOWED, 415 UNSUPPORTED_MEDIA_TYPE
    503 SNAPSHOT_UNAVAILABLE (T-15), 500 INTERNAL_ERROR (traceback só no log)

Rodar localmente:  flask --app bl.api.app run
"""

from __future__ import annotations

from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from bl.domain.errors import InfeasibleOptimizationError, InvalidParametersError, InvalidViewError
from bl.domain.parameters import ModelParameters
from bl.domain.views import View, view_from_dict
from bl.services.portfolio_builder import (
    SNAPSHOT_PATH,
    build_portfolio,
    expected_returns,
    load_snapshot,
    market_portfolio,
)

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"  # black-litterman/frontend


class ApiError(Exception):
    """Erro que a API devolve ao cliente: código, mensagem e status HTTP."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


# erros do próprio Flask -> código e mensagem em português
HTTP_ERRORS = {
    400: ("INVALID_REQUEST", "o corpo da requisição não é um JSON válido"),
    404: ("NOT_FOUND", "rota não encontrada"),
    405: ("METHOD_NOT_ALLOWED", "método não permitido nesta rota"),
    415: ("UNSUPPORTED_MEDIA_TYPE", "o corpo da requisição deve ser JSON (Content-Type: application/json)"),
}

# erro do domínio -> código da API (os demais ValueError viram INVALID_REQUEST)
DOMAIN_CODES = {
    InvalidViewError: "INVALID_VIEW",
    InvalidParametersError: "INVALID_PARAMETERS",
    InfeasibleOptimizationError: "INFEASIBLE_OPTIMIZATION",
}


def error_response(code: str, message: str, status: int):
    """Resposta de erro no formato da API: {"error": {"code", "message"}}, com o status HTTP."""
    return jsonify(error={"code": code, "message": message}), status


def _is_number(x) -> bool:
    """Número de verdade: int ou float, mas não bool (True também é int no Python)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def parse_portfolio_request(body) -> tuple[list[str], list[View], dict, str | None]:
    """Confere o pedido de carteira e devolve tickers, views, parâmetros (tau, max_weight) e nome.

    Só o formato: se os ativos existem e se as views fazem sentido, quem confere é o services/domain.
    Levanta ApiError (400) com o motivo.
    """
    if not isinstance(body, dict):
        raise ApiError("INVALID_REQUEST", 'o corpo deve ser um objeto JSON, como {"tickers": ["PETR4", "VALE3"]}')

    tickers = body.get("tickers")
    if not isinstance(tickers, list) or not tickers or not all(isinstance(t, str) for t in tickers):
        raise ApiError("INVALID_REQUEST", "'tickers' deve ser uma lista não vazia de tickers, como [\"PETR4\", \"VALE3\"]")

    raw_views = body.get("views", [])
    if not isinstance(raw_views, list):
        raise ApiError("INVALID_VIEW", "'views' deve ser uma lista")
    views = []
    for v in raw_views:
        if not isinstance(v, dict) or not _is_number(v.get("expected_return")):
            raise ApiError("INVALID_VIEW", f"view sem 'expected_return' numérico: {v}")
        try:
            views.append(view_from_dict(v))  # tipo desconhecido: InvalidViewError, tratado como os do domínio
        except KeyError as e:
            raise ApiError("INVALID_VIEW", f"view sem o campo {e}: {v}") from None

    params = {}
    for key in ("tau", "max_weight"):
        if key in body:
            if not _is_number(body[key]):
                raise ApiError("INVALID_PARAMETERS", f"'{key}' deve ser um número; veio {body[key]!r}")
            params[key] = body[key]

    name = body.get("name")
    if name is not None and not isinstance(name, str):
        raise ApiError("INVALID_REQUEST", "'name' deve ser um texto")
    return tickers, views, params, name


def register_error_handlers(app: Flask) -> None:
    """Todo erro vira {"error": {"code", "message"}} com o status certo (FR-API-04).

    O Flask usa o tratador mais específico: InvalidViewError (um DomainError, que é ValueError)
    cai no de ValueError, e não no de Exception.
    """

    @app.errorhandler(ApiError)
    def api_error(e: ApiError):
        return error_response(e.code, e.message, e.status)

    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        code, message = HTTP_ERRORS.get(e.code, (e.name.upper().replace(" ", "_"), e.description))
        return error_response(code, message, e.code)

    @app.errorhandler(ValueError)
    def value_error(e: ValueError):
        """Regra violada no services ou no domain: o pedido não pode ser atendido."""
        code = next((c for cls, c in DOMAIN_CODES.items() if isinstance(e, cls)), "INVALID_REQUEST")
        return error_response(code, str(e), 400)

    @app.errorhandler(Exception)
    def unexpected(e: Exception):
        app.logger.exception("erro inesperado")  # traceback só no log do servidor
        return error_response("INTERNAL_ERROR", "erro interno no servidor; tente mais tarde", 500)


def create_app(snapshot_path: Path = SNAPSHOT_PATH, frontend_dir: Path = FRONTEND_DIR) -> Flask:
    """Cria o app Flask com a página, as rotas da API e o tratamento de erros.

    snapshot_path: snapshot lido pelas rotas (nos testes, um snapshot fictício).
    frontend_dir: pasta do index.html; a página só conversa com a API por HTTP (A-11).
    O snapshot é lido a cada requisição: um snapshot novo vale sem reiniciar o servidor.
    """
    app = Flask(__name__)
    app.config["SNAPSHOT_PATH"] = Path(snapshot_path)
    app.json.ensure_ascii = False  # acentos legíveis nas mensagens
    app.json.sort_keys = False     # mantém a ordem dos ativos pedida, em vez da ordem alfabética
    register_error_handlers(app)

    def read_snapshot() -> dict:
        """Snapshot atual; sem snapshot, ApiError 503 (T-15)."""
        try:
            return load_snapshot(app.config["SNAPSHOT_PATH"])
        except FileNotFoundError:
            raise ApiError("SNAPSHOT_UNAVAILABLE", "snapshot indisponível; tente mais tarde", 503) from None

    @app.get("/")
    def page():
        """Página do frontend; sem o arquivo, 404 NOT_FOUND."""
        return send_from_directory(frontend_dir, "index.html")

    @app.get("/api/health")
    def health():
        """Confere se o servidor está no ar."""
        return jsonify(status="ok")

    @app.get("/api/assets")
    def assets():
        """Catálogo: ativos disponíveis, data dos dados e origem de cada dado (FR-API-01)."""
        snap = read_snapshot()
        return jsonify(
            data_as_of=snap["data_as_of"].isoformat(),
            generated_at=snap["generated_at"],
            tickers=snap["tickers"],
            provenance=snap["provenance"],
        )

    @app.post("/api/portfolio")
    def portfolio():
        """Carteira BL dos ativos e views recebidos, com a de mercado para comparar (FR-API-02)."""
        snap = read_snapshot()
        tickers, views, kwargs, name = parse_portfolio_request(request.get_json())
        params = ModelParameters(delta=snap["delta"], **kwargs)  # δ do snapshot, porque Π depende dele
        name = name or f"BL - {snap['data_as_of']:%m/%Y}"

        returns = expected_returns(snap, tickers, views, params)
        bl = build_portfolio(snap, tickers, views, params, name)
        market = market_portfolio(snap, tickers)
        mu, sigma = returns["posterior"], snap["sigma"]

        return jsonify(
            data_as_of=snap["data_as_of"].isoformat(),
            portfolio=bl.to_dict(),
            market_weights={t: float(w) for t, w in market.weights.items()},
            expected_returns={"pi": returns["equilíbrio"].to_dict(), "mu": mu.to_dict()},
            metrics={
                "bl": {"expected_return": bl.expected_return(mu), "volatility": bl.volatility(sigma)},
                "market": {"expected_return": market.expected_return(mu), "volatility": market.volatility(sigma)},
            },
        )

    return app
