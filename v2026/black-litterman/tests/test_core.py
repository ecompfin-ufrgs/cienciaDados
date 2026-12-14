"""Testes do bl/core.py: retornos e covariância (T-11, T-12)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bl.core import _nearest_psd, covariance, excess_returns, simple_returns

DATES = pd.date_range("2020-01-31", periods=6, freq="ME")


def test_simple_returns_sem_preencher_buracos():
    prices = pd.DataFrame({"AAAA3": [10, 11, np.nan, 12.1, 12.1, 13.31]}, index=DATES)
    r = simple_returns(prices)
    assert r.index[0] == DATES[1]  # a primeira data sai
    assert r["AAAA3"].iloc[0] == pytest.approx(0.10)
    assert r["AAAA3"].isna().sum() == 2  # o buraco gera NaN, não um retorno inventado


def test_t11_excesso_mais_cdi_volta_ao_retorno():
    rng = np.random.default_rng(0)
    r = pd.DataFrame(rng.normal(0.01, 0.05, (6, 2)), index=DATES, columns=["AAAA3", "BBBB4"])
    cdi = pd.Series(0.008, index=DATES)
    ex = excess_returns(r, cdi)
    pd.testing.assert_frame_equal(ex.add(cdi, axis=0), r)


def test_excesso_sem_cdi_em_alguma_data():
    r = pd.DataFrame({"AAAA3": [0.01] * 6}, index=DATES)
    with pytest.raises(ValueError, match="sem CDI"):
        excess_returns(r, pd.Series(0.008, index=DATES[:-1]))


def test_t12_covariancia_simetrica_psd_e_anualizada():
    rng = np.random.default_rng(1)
    dates = pd.date_range("2015-01-31", periods=60, freq="ME")
    r = pd.DataFrame(rng.normal(0, 0.06, (60, 4)), index=dates, columns=["A", "B", "C", "D"])
    S = covariance(r)
    assert list(S.index) == list(S.columns) == ["A", "B", "C", "D"]
    assert np.allclose(S, S.T)
    assert np.linalg.eigvalsh(S).min() >= 0
    assert np.allclose(S, np.cov(r.to_numpy(), rowvar=False) * 12)  # mensal x 12


def test_covariancia_usa_so_datas_completas():
    rng = np.random.default_rng(2)
    dates = pd.date_range("2015-01-31", periods=30, freq="ME")
    r = pd.DataFrame(rng.normal(0, 0.05, (30, 2)), index=dates, columns=["A", "B"])
    r.iloc[0, 1] = np.nan
    assert np.allclose(covariance(r), covariance(r.iloc[1:]))


def test_covariancia_com_poucas_datas():
    r = pd.DataFrame(np.ones((3, 3)), columns=["A", "B", "C"])
    with pytest.raises(ValueError, match="mais datas que ativos"):
        covariance(r)


def test_psd_mais_proxima():
    S = np.array([[1.0, 0.9, 0.7], [0.9, 1.0, -0.9], [0.7, -0.9, 1.0]])  # não é PSD
    assert np.linalg.eigvalsh(S).min() < 0
    S_psd = _nearest_psd(S)
    assert np.allclose(S_psd, S_psd.T)
    assert np.linalg.eigvalsh(S_psd).min() >= -1e-12
