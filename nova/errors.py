"""Erreurs du langage NOVA."""

class NovaError(Exception):
    """Classe de base des erreurs NOVA."""


class NovaSyntaxError(NovaError):
    def __init__(self, message: str, line: int, column: int) -> None:
        self.message, self.line, self.column = message, line, column
        super().__init__(f"ligne {line}, colonne {column} : {message}")


class NovaRuntimeError(NovaError):
    """Erreur survenue pendant l'exécution."""
