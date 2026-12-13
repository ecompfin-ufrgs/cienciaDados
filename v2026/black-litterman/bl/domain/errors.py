"""Erros do domínio.

Todos herdam de ValueError: quem captura ValueError continua funcionando,
e quem quiser pode capturar o erro específico.
"""


class DomainError(ValueError):
    """Regra do domínio violada."""


class InvalidAssetError(DomainError):
    """Ativo ou série de preços inválida, ou ativo inexistente."""


class InvalidMarketError(DomainError):
    """Mercado montado com dados inconsistentes."""


class InvalidParametersError(DomainError):
    """Parâmetros do modelo fora das regras."""


class InvalidPortfolioError(DomainError):
    """Carteira com pesos inválidos."""


class InvalidViewError(DomainError):
    """View com ativo desconhecido, ou views duplicadas ou dependentes."""


class InfeasibleOptimizationError(DomainError):
    """A otimização não tem solução com as restrições pedidas."""
