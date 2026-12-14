"""
Projeto de aplicação do modelo de Black Litterman
O projeto calcula uma carteira ótima com base no modelo de Black-Litteman usando ativos mais liquidos do mercado de ações brasileiras.  
Autor: Vitor e Sergio
Data de Criação: 2026-10-15
Versão: 0.0.1

Uso:
    python -m bl snapshot --tickers PETR4 VALE3 ITUB4 BBDC4 WEGE3 ABEV3 B3SA3 BBAS3
    python -m bl carteira --tickers PETR4 VALE3 ITUB4 WEGE3 --view "WEGE3=10" --view "ITUB4>BBDC4=3"

Views: ATIVO=q (absoluta) e A>B=q (relativa), com q em % ao ano acima do CDI.
"""

from __future__ import annotations

import argparse
import re
import sys
from datetime import date
from pathlib import Path

from bl.data.errors import DataUnavailableError
from bl.domain.parameters import ModelParameters
from bl.domain.views import AbsoluteView, RelativeView, View
from bl.services.portfolio_builder import (
    PORTFOLIO_DIR,
    SNAPSHOT_PATH,
    build_portfolio,
    expected_returns,
    load_snapshot,
    market_portfolio,
    save_portfolio,
)
from bl.study.snapshot import make_snapshot, save_snapshot

VIEW_PATTERN = re.compile(r"\s*([A-Z0-9]+)\s*(?:>\s*([A-Z0-9]+)\s*)?=\s*([-+]?\d+(?:[.,]\d+)?)\s*%?\s*")


def parse_view(text: str) -> View:
    """'WEGE3=10' -> AbsoluteView(0.10, 'WEGE3'); 'ITUB4>BBDC4=3' -> RelativeView(0.03, 'ITUB4', 'BBDC4').

    q em % ao ano acima do CDI. Levanta ValueError se o texto estiver fora do formato.
    """
    m = VIEW_PATTERN.fullmatch(text.upper())
    if not m:
        raise ValueError(f"view fora do formato: {text!r}; use ATIVO=q ou A>B=q, com q em % a.a.")
    first, second, q = m.groups()
    q = float(q.replace(",", ".")) / 100
    return RelativeView(q, long_asset=first, short_asset=second) if second else AbsoluteView(q, first)


def format_view(view: View) -> str:
    """Inverso de parse_view: AbsoluteView(0.10, 'WEGE3') -> 'WEGE3=10%'; RelativeView -> 'ITUB4>BBDC4=3%'."""
    q = f"{view.expected_return * 100:g}%"
    if isinstance(view, RelativeView):
        return f"{view.long_asset}>{view.short_asset}={q}"
    return f"{view.asset}={q}"


def _cmd_snapshot(args: argparse.Namespace) -> None:
    snap = make_snapshot(args.tickers, args.start, args.end, delta=args.delta)
    save_snapshot(snap, args.snapshot)
    print(f"snapshot gravado em {args.snapshot}")
    print(f"dados até {snap['data_as_of']} | {len(snap['tickers'])} ativos | delta {snap['delta']}")


def _cmd_carteira(args: argparse.Namespace, views: list[View]) -> None:
    snap = load_snapshot(args.snapshot)
    kwargs = {"tau": args.tau, "delta": snap["delta"]}
    if args.max_weight is not None:
        kwargs["max_weight"] = args.max_weight / 100
    params = ModelParameters(**kwargs)
    name = args.name or f"BL - {snap['data_as_of']:%m/%Y}"

    retornos = expected_returns(snap, args.tickers, views, params)
    carteira = build_portfolio(snap, args.tickers, views, params, name)
    mercado = market_portfolio(snap, args.tickers)
    path = save_portfolio(carteira, args.dir)

    sigma = snap["sigma"]
    mu = retornos["posterior"]
    table = carteira.compare(mercado).rename(columns={"esta": "BL", "outra": "mercado"})
    table = table.join(retornos.rename(columns={"equilíbrio": "Π", "posterior": "μ"}))
    print(f"{carteira.name} | dados até {snap['data_as_of']} | peso máximo {params.max_weight:.0%}")
    print(f"views: {', '.join(format_view(v) for v in carteira.views) or 'nenhuma'}")
    print("pesos e retornos esperados (Π, μ: % a.a. acima do CDI)")
    print((table * 100).round(1).to_string(float_format="{:.1f}%".format))
    print(f"retorno esperado (μ): BL {carteira.expected_return(mu):.1%} | mercado {mercado.expected_return(mu):.1%}")
    print(f"volatilidade:         BL {carteira.volatility(sigma):.1%} | mercado {mercado.volatility(sigma):.1%}")
    print(f"carteira gravada em {path}")


def main(argv: list[str] | None = None) -> int:
    """Comandos locais: snapshot e carteira. Devolve o código de saída."""
    parser = argparse.ArgumentParser(prog="python -m bl", description="Carteiras Black-Litterman com ações da B3.")
    sub = parser.add_subparsers(dest="command", required=True)

    s = sub.add_parser("snapshot", help="coleta os dados e gera o snapshot")
    s.add_argument("--tickers", nargs="+", required=True)
    s.add_argument("--start", type=date.fromisoformat, default=date(2012, 1, 1), help="início da janela de Σ (AAAA-MM-DD)")
    s.add_argument("--end", type=date.fromisoformat, default=date.today(), help="fim da janela; usa o último mês completo")
    s.add_argument("--delta", type=float, default=2.5)
    s.add_argument("--snapshot", type=Path, default=SNAPSHOT_PATH)

    c = sub.add_parser("carteira", help="monta e grava uma carteira a partir do snapshot")
    c.add_argument("--tickers", nargs="+", required=True)
    c.add_argument("--view", action="append", default=[], help='"ATIVO=q" ou "A>B=q", q em %% a.a. acima do CDI')
    c.add_argument("--max-weight", type=float, default=None, help="peso máximo por ativo, em %% (padrão do modelo: 50)")
    c.add_argument("--tau", type=float, default=0.05)
    c.add_argument("--name", default=None)
    c.add_argument("--snapshot", type=Path, default=SNAPSHOT_PATH)
    c.add_argument("--dir", type=Path, default=PORTFOLIO_DIR, help="pasta das carteiras gravadas")

    args = parser.parse_args(argv)
    try:
        if args.command == "snapshot":
            _cmd_snapshot(args)
        else:
            try:
                views = [parse_view(v) for v in args.view]
            except ValueError as e:
                parser.error(str(e))
            _cmd_carteira(args, views)
    except FileNotFoundError:
        print("erro: snapshot não encontrado; rode antes: python -m bl snapshot --tickers ...", file=sys.stderr)
        return 1
    except (ValueError, DataUnavailableError) as e:  # domínio e validação (ValueError) e coleta sem dado
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
