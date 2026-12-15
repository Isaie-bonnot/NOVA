"""Lancement : python -m nova chemin/vers/fichier.nova."""

import argparse
from pathlib import Path

from .errors import NovaError
from .runner import run_source


def main() -> int:
    cli = argparse.ArgumentParser(description="Interpréteur bootstrap du langage NOVA")
    cli.add_argument("file", type=Path, help="fichier source .nova à exécuter")
    args = cli.parse_args()
    try:
        run_source(args.file.read_text(encoding="utf-8"))
    except OSError as error:
        print(f"Erreur de fichier : {error}")
        return 1
    except NovaError as error:
        print(f"Erreur NOVA : {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
