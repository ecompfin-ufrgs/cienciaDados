"""Erros da coleta de dados."""

from __future__ import annotations


class SourceError(Exception):
    """A fonte não entregou o dado pedido; o pipeline tenta a próxima fonte."""


class DataUnavailableError(Exception):
    """Nenhuma fonte entregou o dado."""
