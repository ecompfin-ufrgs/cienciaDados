"""Parâmetros do modelo Black-Litterman."""

from dataclasses import dataclass

from bl.domain.errors import InvalidParametersError


@dataclass(frozen=True)
class ModelParameters:
    """Configuração do modelo, validada ao ser criada.

    Regras: tau > 0, delta > 0 e 0 < max_weight <= 1.
    """

    tau: float = 0.05         # incerteza do prior
    delta: float = 2.5        # aversão ao risco
    max_weight: float = 0.50  # peso máximo por ativo (padrão 50%; 1.0 = sem limite)

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        """Levanta InvalidParametersError se as regras não forem atendidas."""
        # "not x > 0" também recusa NaN, que falha em qualquer comparação
        if not self.tau > 0:
            raise InvalidParametersError(f"tau deve ser > 0; veio {self.tau}")
        if not self.delta > 0:
            raise InvalidParametersError(f"delta deve ser > 0; veio {self.delta}")
        if not 0 < self.max_weight <= 1:
            raise InvalidParametersError(f"max_weight deve estar em (0, 1]; veio {self.max_weight}")
