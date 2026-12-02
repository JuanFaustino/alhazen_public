"""Erros do domínio."""


class SemSolucaoError(Exception):
    """A otimização não encontrou solução viável (por exemplo, k inviável na ε-restrição).

    Carrega o tempo gasto até desistir, que entra no esforço total da varredura.
    """

    def __init__(self, mensagem: str, *, tempo_seg: float = 0.0) -> None:
        super().__init__(mensagem)
        self.tempo_seg = tempo_seg


class SolucaoInvalidaError(Exception):
    """A solução viola o modelo (R2, R3 ou R5) ou é incoerente com o fluxo que carrega."""
