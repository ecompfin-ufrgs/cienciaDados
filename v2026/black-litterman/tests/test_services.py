"""Testes do bl/services/portfolio_builder.py e do bl/__main__.py (T-14)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bl.__main__ import format_view, main, parse_view
from bl.domain.errors import InvalidViewError
from bl.domain.parameters import ModelParameters
from bl.domain.portfolio import Strategy
from bl.domain.views import AbsoluteView, RelativeView
from bl.services.portfolio_builder import (
    build_portfolio,
    expected_returns,
    load_portfolio,
    load_snapshot,
    market_portfolio,
    save_portfolio,
)
from conftest import DATA_AS_OF

ESCOLHA = ["CCCC3", "AAAA3", "DDDD3"]  # 3 dos 5, fora da ordem do snapshot
LIVRE = ModelParameters(max_weight=1.0)


@pytest.fixture
def snap(snapshot_path):
    return load_snapshot(snapshot_path)


def test_load_snapshot(snap, sigma, caps):
    pd.testing.assert_frame_equal(snap["sigma"], sigma)
    assert snap["market_caps"].to_dict() == caps.to_dict()
    assert snap["data_as_of"] == DATA_AS_OF and snap["delta"] == 2.5
    assert snap["provenance"]["prices"]["source"] == "teste"  # dicionário, não Provenance


def test_t14_recorte_do_snapshot(snap, caps):
    carteira = build_portfolio(snap, ESCOLHA, [], LIVRE, "sem views")
    w_mkt = caps[ESCOLHA] / caps[ESCOLHA].sum()
    assert list(carteira.weights.index) == ESCOLHA
    assert np.allclose(carteira.weights, w_mkt, atol=1e-4)
    assert np.allclose(market_portfolio(snap, ESCOLHA).weights, w_mkt)


def test_build_portfolio_com_view(snap):
    bl = build_portfolio(snap, ESCOLHA, [AbsoluteView(0.15, "DDDD3")], ModelParameters(), "BL")
    mercado = market_portfolio(snap, ESCOLHA)
    assert (bl.weights <= 0.5 + 1e-6).all()
    assert bl.weights["DDDD3"] > mercado.weights["DDDD3"]
    assert bl.reference_date == DATA_AS_OF and bl.strategy is Strategy.BLACK_LITTERMAN
    assert bl.views == (AbsoluteView(0.15, "DDDD3"),)  # a carteira guarda as views
    assert mercado.views == ()


def test_expected_returns(snap):
    r0 = expected_returns(snap, ESCOLHA, [], LIVRE)
    assert list(r0.columns) == ["equilíbrio", "posterior"] and list(r0.index) == ESCOLHA
    assert np.allclose(r0["posterior"], r0["equilíbrio"])  # sem views, μ = Π

    mercado = market_portfolio(snap, ESCOLHA)
    s = snap["sigma"].loc[ESCOLHA, ESCOLHA]
    w = mercado.weights
    assert mercado.expected_return(r0["equilíbrio"]) == pytest.approx(2.5 * w @ s @ w)  # Π = δΣw

    r = expected_returns(snap, ESCOLHA, [AbsoluteView(0.15, "DDDD3")], LIVRE)
    assert r.loc["DDDD3", "equilíbrio"] < r.loc["DDDD3", "posterior"] < 0.15


@pytest.mark.parametrize("tickers, views, erro", [
    (["AAAA3", "ZZZZ3"], [], ValueError),
    (["AAAA3", "AAAA3"], [], ValueError),
    (ESCOLHA, [AbsoluteView(0.1, "BBBB4")], InvalidViewError),
])
def test_build_portfolio_erros(snap, tickers, views, erro):
    with pytest.raises(erro):
        build_portfolio(snap, tickers, views, ModelParameters(), "x")


def test_snapshot_ausente(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_snapshot(tmp_path / "nao_existe.json")


def test_carteira_gravada_volta_igual(snap, tmp_path):
    bl = build_portfolio(snap, ESCOLHA, [AbsoluteView(0.15, "DDDD3")], ModelParameters(), "BL")
    path = save_portfolio(bl, tmp_path / "carteiras")
    assert path.name == f"{bl.id}.json"
    volta = load_portfolio(path)
    assert volta == bl and volta.weights.equals(bl.weights) and volta.parameters == bl.parameters
    assert volta.views == bl.views


# ---------- __main__ ----------

@pytest.mark.parametrize("texto, view", [
    ("WEGE3=10", AbsoluteView(0.10, "WEGE3")),
    ("itub4 > bbdc4 = 3", RelativeView(0.03, "ITUB4", "BBDC4")),
    ("PETR4=-2,5%", AbsoluteView(-0.025, "PETR4")),
])
def test_parse_view(texto, view):
    assert parse_view(texto) == view


@pytest.mark.parametrize("view, texto", [
    (AbsoluteView(0.10, "WEGE3"), "WEGE3=10%"),
    (RelativeView(0.03, "ITUB4", "BBDC4"), "ITUB4>BBDC4=3%"),
])
def test_format_view(view, texto):
    assert format_view(view) == texto


@pytest.mark.parametrize("texto", ["WEGE3=10", "ITUB4>BBDC4=3", "PETR4=-2,5", "VALE3=0,25"])
def test_format_view_e_o_inverso_de_parse_view(texto):
    v = parse_view(texto)
    assert parse_view(format_view(v)) == v


@pytest.mark.parametrize("texto", ["WEGE3", "WEGE3=dez", "A>B>C=1", "=10"])
def test_parse_view_fora_do_formato(texto):
    with pytest.raises(ValueError):
        parse_view(texto)


def test_comando_carteira(snapshot_path, tmp_path, capsys):
    pasta = tmp_path / "carteiras"
    codigo = main(["carteira", "--snapshot", str(snapshot_path), "--dir", str(pasta),
                   "--tickers", *ESCOLHA, "--view", "DDDD3=15"])
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "views: DDDD3=15%" in saida
    assert "retorno esperado" in saida and "volatilidade" in saida
    gravadas = list(pasta.glob("*.json"))
    assert len(gravadas) == 1
    carteira = load_portfolio(gravadas[0])
    assert carteira.weights.sum() == pytest.approx(1)
    assert carteira.views == (AbsoluteView(0.15, "DDDD3"),)  # as views do comando ficam gravadas


def test_comando_carteira_erros(snapshot_path, tmp_path, capsys):
    assert main(["carteira", "--snapshot", str(snapshot_path), "--dir", str(tmp_path),
                 "--tickers", "AAAA3", "ZZZZ3"]) == 1
    assert main(["carteira", "--snapshot", str(tmp_path / "nao_existe.json"), "--tickers", "AAAA3"]) == 1
    assert "erro:" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:  # view fora do formato: argparse sai com 2
        main(["carteira", "--snapshot", str(snapshot_path), "--tickers", "AAAA3", "--view", "AAAA3"])
    assert e.value.code == 2
