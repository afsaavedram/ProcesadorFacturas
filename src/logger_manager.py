from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path


def build_logger(log_dir: Path, level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("procesador_facturas")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    # Evita handlers duplicados si se ejecuta más de una vez en la misma sesión
    if logger.handlers:
        return logger

    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"proceso_{timestamp}.log"

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info("Logger inicializado. Archivo de log: %s", log_file)
    return logger
