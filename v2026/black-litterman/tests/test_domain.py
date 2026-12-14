"""Testes do bl/domain: parâmetros, carteira, views e modelo (T-02 a T-09)."""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from bl.domain.errors import (
    InfeasibleOptimizationError,
    InvalidParametersError,
    InvalidPortfolioError,
    InvalidViewError,
)
from bl.domain.model import _combine, omega, optimize, pick_matrix, posterior, prior
from bl.domain.parameters import ModelParameters
from bl.domain.portfolio import Portfolio, Strategy
from bl.domain.views import AbsoluteView, RelativeView, view_from_dict

D = date(2026, 11, 30)
LIVRE = ModelParameters(max_weight=1.0)  # sem limite de peso


# ---------- parâmetros ----------

def test_parametros_padrao():
    p = ModelParameters()
    assert (p.tau, p.delta, p.max_weight) == (0.05, 2.5, 0.50)


@pytest.mark.parametrize("kwargs", [{"tau": 0}, {"delta": -1}, {"max_weight": 0}, {"max_weight": 1.5},
                                    {"tau": float("nan")}])
def test_parametros_invalidos(kwargs):
    with pytest.raises(InvalidParametersError):
        ModelParameters(**kwargs)


# ---------- carteira ----------

def _carteira(weights: dict) -> Portfolio:
    return Portfolio(weights=pd.Series(weights, dtype=float), reference_date=D, name="teste")


@pytest.mark.parametrize("weights", [{}, {"AAAA3": 0.5, "BBBB4": 0.4}, {"AAAA3": 1.2, "BBBB4": -0.2}])
def test_carteira_invalida(weights):
    with pytest.raises(InvalidPortfolioError):
        _carteira(weights)


def test_carteira_e_entidade():
    a, b = _carteira({"AAAA3": 1.0}), _carteira({"AAAA3": 1.0})
    assert a != b and a == a  # mesmos pesos, carteiras diferentes


def test_carteira_retorno_e_volatilidade(sigma):
    p = _carteira({"BBBB4": 0.4, "AAAA3": 0.6})  # fora da ordem de sigma
    mu = pd.Series(0.1, index=sigma.index)
    assert p.expected_return(mu) == pytest.approx(0.1)
    w = np.array([0.6, 0.4])
    s = sigma.loc[["AAAA3", "BBBB4"], ["AAAA3", "BBBB4"]].to_numpy()
    assert p.volatility(sigma) == pytest.approx(np.sqrt(w @ s @ w))


def test_carteira_compare():
    t = _carteira({"AAAA3": 1.0}).compare(_carteira({"BBBB4": 1.0}))
    assert t.loc["AAAA3", "diferença"] == 1.0 and t.loc["BBBB4", "diferença"] == -1.0


def test_carteira_to_dict_from_dict():
    views = [AbsoluteView(0.10, "AAAA3"), RelativeView(0.03, "BBBB4", "AAAA3")]
    p = Portfolio(weights=pd.Series({"AAAA3": 0.7, "BBBB4": 0.3}), reference_date=D, name="BL",
                  strategy=Strategy.BLACK_LITTERMAN, parameters=ModelParameters(), views=views)
    assert p.views == tuple(views)  # lista vira tupla
    volta = Portfolio.from_dict(json.loads(json.dumps(p.to_dict())))
    assert volta == p and volta.weights.equals(p.weights)
    assert volta.parameters == p.parameters and volta.strategy is p.strategy
    assert volta.views == p.views


def test_carteira_sem_views():
    p = _carteira({"AAAA3": 1.0})
    assert p.views == () and p.to_dict()["views"] == []
    antiga = {k: v for k, v in p.to_dict().items() if k != "views"}  # gravada antes de existir o campo
    assert Portfolio.from_dict(antiga).views == ()


def test_carteira_com_view_de_ativo_fora():
    with pytest.raises(InvalidViewError):
        Portfolio(pd.Series({"AAAA3": 1.0}), D, "x", views=[AbsoluteView(0.1, "ZZZZ3")])


# ---------- views ----------

def test_pick_row():
    assets = ["AAAA3", "BBBB4", "CCCC3"]
    assert list(AbsoluteView(0.1, "BBBB4").pick_row(assets)) == [0, 1, 0]
    assert list(RelativeView(0.02, "CCCC3", "AAAA3").pick_row(assets)) == [-1, 0, 1]


@pytest.mark.parametrize("view", [AbsoluteView(0.1, "AAAA3"), RelativeView(-0.025, "BBBB4", "CCCC3")])
def test_view_to_dict_from_dict(view):
    assert view_from_dict(json.loads(json.dumps(view.to_dict()))) == view


def test_view_tipo_desconhecido():
    with pytest.raises(InvalidViewError):
        view_from_dict({"type": "outra", "expected_return": 0.1})


@pytest.mark.parametrize("view", [AbsoluteView(0.1, "ZZZZ3"), RelativeView(0.1, "AAAA3", "AAAA3")])
def test_view_invalida(view):
    with pytest.raises(InvalidViewError):
        view.validate(["AAAA3", "BBBB4"])


# ---------- modelo ----------

def test_prior_e_delta_sigma_wmkt(sigma, caps):
    pi = prior(caps, sigma, ModelParameters())
    w = (caps / caps.sum()).to_numpy()
    assert np.allclose(pi, 2.5 * sigma.to_numpy() @ w)


def test_prior_renormaliza_market_caps(sigma, caps):
    sub = sigma.loc[["CCCC3", "AAAA3"], ["CCCC3", "AAAA3"]]
    w = np.array([120, 400]) / 520
    assert np.allclose(prior(caps, sub, ModelParameters()), 2.5 * sub.to_numpy() @ w)


def test_t02_sem_views(sigma, caps):
    pi = prior(caps, sigma, LIVRE)
    mu = posterior(pi, [], sigma, LIVRE)
    assert np.allclose(mu, pi)
    w = optimize(mu, sigma, LIVRE, D, "x").weights
    assert np.allclose(w, caps / caps.sum(), atol=1e-4)  # sem restrições, w* = w_mkt


def test_t03_omega_proximo_de_zero(sigma, caps):
    pi = prior(caps, sigma, LIVRE).to_numpy()
    P, Q = pick_matrix([AbsoluteView(0.15, "DDDD3"), RelativeView(0.02, "AAAA3", "BBBB4")], list(sigma.index))
    mu = _combine(pi, 0.05 * sigma.to_numpy(), P, Q, np.eye(2) * 1e-12)
    assert np.allclose(P @ mu, Q, atol=1e-8)


def test_t04_view_neutra(sigma, caps):
    pi = prior(caps, sigma, LIVRE)
    neutra = AbsoluteView(float(pi["DDDD3"]), "DDDD3")  # Q = PΠ
    assert np.allclose(posterior(pi, [neutra], sigma, LIVRE), pi)


def test_t05_omega_muito_grande(sigma, caps):
    pi = prior(caps, sigma, LIVRE).to_numpy()
    P, Q = pick_matrix([AbsoluteView(0.30, "DDDD3")], list(sigma.index))
    mu = _combine(pi, 0.05 * sigma.to_numpy(), P, Q, np.eye(1) * 1e12)
    assert np.allclose(mu, pi, atol=1e-8)


def test_omega_he_litterman(sigma):
    P, _ = pick_matrix([AbsoluteView(0.1, "AAAA3")], list(sigma.index))
    assert omega(P, sigma, 0.05)[0, 0] == pytest.approx(0.05 * sigma.loc["AAAA3", "AAAA3"])


def test_view_puxa_o_retorno(sigma, caps):
    pi = prior(caps, sigma, LIVRE)
    mu = posterior(pi, [AbsoluteView(0.15, "DDDD3")], sigma, LIVRE)
    assert pi["DDDD3"] < mu["DDDD3"] < 0.15


def test_t06_outra_ordem(sigma, caps):
    views = [AbsoluteView(0.15, "DDDD3"), RelativeView(0.02, "AAAA3", "BBBB4")]
    params = ModelParameters()

    def pesos(s):
        mu = posterior(prior(caps, s, params), views, s, params)
        return optimize(mu, s, params, D, "x").weights

    ordem = ["EEEE3", "CCCC3", "AAAA3", "DDDD3", "BBBB4"]
    w1, w2 = pesos(sigma), pesos(sigma.loc[ordem, ordem])
    assert list(w2.index) == ordem
    assert np.allclose(w1, w2.loc[w1.index], atol=1e-6)


@pytest.mark.parametrize("views", [
    [AbsoluteView(0.1, "AAAA3"), AbsoluteView(0.2, "AAAA3")],                       # duplicada
    [RelativeView(0.01, "AAAA3", "BBBB4"), RelativeView(0.01, "BBBB4", "CCCC3"),
     RelativeView(0.02, "AAAA3", "CCCC3")],                                          # dependente
])
def test_t07_views_invalidas(views):
    with pytest.raises(InvalidViewError):
        pick_matrix(views, ["AAAA3", "BBBB4", "CCCC3"])


def test_t07_erro_e_value_error():
    assert issubclass(InvalidViewError, ValueError)


def test_t08_restricoes():
    # 8 ativos e limite de 20%: com 5 ativos a única carteira possível seria 20% em cada
    tick = [f"AAA{i}3" for i in range(8)]
    vol = np.linspace(0.15, 0.40, 8)
    corr = np.full((8, 8), 0.4) + 0.6 * np.eye(8)
    s = pd.DataFrame(np.outer(vol, vol) * corr, index=tick, columns=tick)
    caps = pd.Series(np.linspace(800, 100, 8), index=tick)
    params = ModelParameters(max_weight=0.20)
    views = [AbsoluteView(0.30, tick[-1])]
    mu = posterior(prior(caps, s, params), views, s, params)
    carteira = optimize(mu, s, params, D, "x", views)
    assert carteira.views == tuple(views)  # a carteira registra as views
    w = carteira.weights
    assert w.sum() == pytest.approx(1, abs=1e-6)
    assert (w >= 0).all() and (w <= 0.20 + 1e-6).all()


def test_t08_limite_padrao_50(sigma, caps):
    params = ModelParameters()
    w = optimize(prior(caps, sigma, params), sigma, params, D, "x").weights
    assert (w <= 0.50 + 1e-6).all() and w.sum() == pytest.approx(1, abs=1e-6)


def test_t09_problema_inviavel(sigma):
    s = sigma.iloc[:3, :3]
    with pytest.raises(InfeasibleOptimizationError, match="pelo menos 5 ativos"):
        optimize(pd.Series(0.1, index=s.index), s, ModelParameters(max_weight=0.20), D, "x")
