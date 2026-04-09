from __future__ import annotations

import argparse

from src.app import run


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Procesador local de facturas PDF a Excel"
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Modo técnico: reconstruye y reconcilia todo desde la carpeta actual",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    raise SystemExit(run(full_rebuild=args.rebuild))
