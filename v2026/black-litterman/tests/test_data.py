"""Testes do bl/data e do snapshot, sem rede: as fontes são trocadas por funções falsas."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

import bl.data.pipeline as pipeline
from bl.data.errors import DataUnavailableError, SourceError
from bl.data.provenance import Provenance
from bl.data.storage import exists, load, save
from bl.study.snapshot import make_snapshot

TICKERS = ["AAAA3", "BBBB4", "CCCC3"]
DATES = pd.date_range("2012-01-31", "2026-11-30", freq="ME")


def fake_prices(tickers, start, end):
    rng = np.random.default_rng(0)
    r = rng.normal(0.01, 0.06, (len(DATES), len(tickers)))
    prices = pd.DataFrame(10 * np.cumprod(1 + r, axis=0), index=DATES, columns=tickers)
    return prices, Provenance.from_data("fake", prices)


def fake_cdi(start, end):
    cdi = pd.Series(0.008, index=DATES, name="cdi")
    return cdi, Provenance.from_data("fake", cdi)


def fake_caps(tickers, as_of):
    caps = pd.Series(np.linspace(300e9, 100e9, len(tickers)), index=tickers)
    end = DATES[-1].date()
    return caps, Provenance("fake", pd.Timestamp.now(tz="UTC").to_pydatetime(), end, end)


def failing(**kwargs):
    raise SourceError("fora do ar")


@pytest.fixture
def fake_sources(monkeypatch):
    """Troca as fontes do pipeline pelas falsas."""
    monkeypatch.setitem(pipeline.SOURCES, "prices", [fake_prices])
    monkeypatch.setitem(pipeline.SOURCES, "cdi", [fake_cdi])
    monkeypatch.setitem(pipeline.SOURCES, "market_caps", [fake_caps])


def test_storage_ida_e_volta(tmp_path):
    cdi, prov = fake_cdi(None, None)
    save(cdi, "cdi", prov, tmp_path)
    assert exists("cdi", tmp_path)
    volta, prov2 = load("cdi", tmp_path)
    pd.testing.assert_series_equal(volta, cdi, check_freq=False)
    assert prov2 == prov


def test_storage_nome_invalido(tmp_path):
    with pytest.raises(ValueError):
        save(pd.Series([1.0]), "Nome Ruim", Provenance.snapshot("x"), tmp_path)


def test_pipeline_grava_o_dado(tmp_path, fake_sources):
    data, prov = pipeline.run_dataset("cdi", tmp_path, start=date(2012, 1, 1), end=date(2026, 12, 1))
    assert exists("cdi", tmp_path) and prov.source == "fake"


@pytest.mark.parametrize("ruim", [
    pd.Series(dtype=float),                                                   # vazio
    pd.Series([1.0, -1.0], index=DATES[:2]),                                  # preço <= 0
    pd.Series([1.0, 2.0], index=pd.to_datetime(["2020-01-15", "2020-02-15"])),  # fora do fim do mês
])
def test_pipeline_recusa_dado_ruim(ruim):
    with pytest.raises(SourceError):
        pipeline._validate("prices", ruim)


def test_pipeline_tenta_a_proxima_fonte(tmp_path, monkeypatch):
    monkeypatch.setitem(pipeline.SOURCES, "cdi", [failing, fake_cdi])
    _, prov = pipeline.run_dataset("cdi", tmp_path, start=None, end=None)
    assert prov.source == "fake"


def test_pipeline_cdi_usa_o_ultimo_gravado(tmp_path, monkeypatch, fake_sources):
    pipeline.run_dataset("cdi", tmp_path, start=None, end=None)  # grava
    monkeypatch.setitem(pipeline.SOURCES, "cdi", [failing])
    data, prov = pipeline.run_dataset("cdi", tmp_path, start=None, end=None)
    assert prov.source == "fake" and len(data) == len(DATES)


def test_pipeline_sem_dado(tmp_path, monkeypatch):
    monkeypatch.setitem(pipeline.SOURCES, "cdi", [failing])  # nada gravado
    with pytest.raises(DataUnavailableError):
        pipeline.run_dataset("cdi", tmp_path, start=None, end=None)
    monkeypatch.setitem(pipeline.SOURCES, "prices", [failing])  # preços não usam o gravado
    with pytest.raises(DataUnavailableError):
        pipeline.run_dataset("prices", tmp_path, tickers=TICKERS, start=None, end=None)


def test_make_snapshot(tmp_path, fake_sources):
    snap = make_snapshot(TICKERS, date(2012, 1, 1), date(2026, 12, 13), directory=tmp_path)
    assert snap["data_as_of"] == "2026-11-30"
    assert snap["tickers"] == TICKERS
    S = np.array(snap["sigma"])
    assert S.shape == (3, 3) and np.allclose(S, S.T)
    assert set(snap["provenance"]) == {"prices", "cdi", "market_caps"}


def test_make_snapshot_market_cap_de_outro_mes(tmp_path, fake_sources, monkeypatch):
    def caps_antigos(tickers, as_of):
        caps, prov = fake_caps(tickers, as_of)
        return caps, Provenance("fake", prov.collected_at, date(2026, 10, 31), date(2026, 10, 31))

    monkeypatch.setitem(pipeline.SOURCES, "market_caps", [caps_antigos])
    with pytest.raises(ValueError, match="market cap de"):
        make_snapshot(TICKERS, date(2012, 1, 1), date(2026, 12, 13), directory=tmp_path)
