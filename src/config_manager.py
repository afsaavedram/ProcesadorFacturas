from __future__ import annotations

import json
import sys
from pathlib import Path

from .models import AppConfig


class ConfigError(Exception):
    pass


def get_project_root() -> Path:
    """
    Devuelve la raíz del proyecto:
    - En desarrollo: carpeta raíz del repo/proyecto
    - En .exe (PyInstaller): carpeta donde vive el ejecutable
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[1]


def get_config_path() -> Path:
    return get_project_root() / "config" / "config.local.json"


def _resolve_path(project_root: Path, value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = project_root / path
    return path.resolve()


def load_raw_config() -> dict:
    config_path = get_config_path()

    if not config_path.exists():
        raise ConfigError(f"No se encontró el archivo de configuración: {config_path}")

    try:
        return json.loads(config_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"JSON inválido en {config_path}: {exc}") from exc


def save_raw_config(data: dict) -> None:
    config_path = get_config_path()
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def update_config_paths(carpeta_facturas: str, archivo_excel: str) -> None:
    data = load_raw_config()
    data.setdefault("paths", {})
    data["paths"]["carpeta_facturas"] = carpeta_facturas
    data["paths"]["archivo_excel"] = archivo_excel
    save_raw_config(data)


def load_config() -> AppConfig:
    project_root = get_project_root()
    raw = load_raw_config()

    try:
        paths = raw["paths"]
        excel = raw["excel"]
        processing = raw["processing"]
        columns = raw["columns"]
        logging_cfg = raw["logging"]
    except KeyError as exc:
        raise ConfigError(
            f"Falta la sección requerida en config.local.json: {exc}"
        ) from exc

    carpeta_facturas_str = str(paths.get("carpeta_facturas", "")).strip()
    archivo_excel_str = str(paths.get("archivo_excel", "")).strip()
    directorio_logs_str = str(paths.get("directorio_logs", "logs")).strip()
    archivo_estado_str = str(paths.get("archivo_estado", "data/state.json")).strip()

    if not carpeta_facturas_str:
        raise ConfigError(
            "La ruta 'paths.carpeta_facturas' está vacía en config/config.local.json"
        )

    if not archivo_excel_str:
        raise ConfigError(
            "La ruta 'paths.archivo_excel' está vacía en config/config.local.json"
        )

    carpeta_facturas = _resolve_path(project_root, carpeta_facturas_str)
    archivo_excel = _resolve_path(project_root, archivo_excel_str)
    directorio_logs = _resolve_path(project_root, directorio_logs_str)
    archivo_estado = _resolve_path(project_root, archivo_estado_str)

    hoja_excel = str(excel.get("hoja", "")).strip()
    tabla_excel = str(excel.get("tabla", "")).strip()

    if not hoja_excel:
        raise ConfigError("La propiedad 'excel.hoja' no puede estar vacía.")
    if not tabla_excel:
        raise ConfigError("La propiedad 'excel.tabla' no puede estar vacía.")

    procesar_subcarpetas = bool(processing.get("procesar_subcarpetas", False))
    criterio_factura_vigente = str(
        processing.get("criterio_factura_vigente", "modified_datetime")
    ).strip()
    processing_mode = str(processing.get("mode", "incremental")).strip().lower()
    valor_estado_activo = (
        str(processing.get("valor_estado_activo", "Activo")).strip() or "Activo"
    )

    if criterio_factura_vigente not in {"modified_datetime", "created_datetime"}:
        raise ConfigError(
            "El valor de 'processing.criterio_factura_vigente' debe ser "
            "'modified_datetime' o 'created_datetime'."
        )

    if processing_mode not in {"incremental", "full_rebuild"}:
        raise ConfigError(
            "El valor de 'processing.mode' debe ser 'incremental' o 'full_rebuild'."
        )

    if not isinstance(columns, dict) or not columns:
        raise ConfigError("La sección 'columns' debe existir y no puede estar vacía.")

    log_level = str(logging_cfg.get("level", "INFO")).upper().strip() or "INFO"

    return AppConfig(
        project_root=project_root,
        carpeta_facturas=carpeta_facturas,
        archivo_excel=archivo_excel,
        directorio_logs=directorio_logs,
        archivo_estado=archivo_estado,
        hoja_excel=hoja_excel,
        tabla_excel=tabla_excel,
        procesar_subcarpetas=procesar_subcarpetas,
        criterio_factura_vigente=criterio_factura_vigente,
        processing_mode=processing_mode,
        valor_estado_activo=valor_estado_activo,
        columns=columns,
        log_level=log_level,
    )


def validate_runtime_paths(config: AppConfig) -> list[str]:
    errors: list[str] = []

    if not config.carpeta_facturas.exists():
        errors.append(f"La carpeta de facturas no existe: {config.carpeta_facturas}")
    elif not config.carpeta_facturas.is_dir():
        errors.append(
            f"La ruta de facturas no es una carpeta válida: {config.carpeta_facturas}"
        )

    if not config.archivo_excel.exists():
        errors.append(f"El archivo Excel no existe: {config.archivo_excel}")
    elif not config.archivo_excel.is_file():
        errors.append(
            f"La ruta de Excel no es un archivo válido: {config.archivo_excel}"
        )

    config.directorio_logs.mkdir(parents=True, exist_ok=True)
    config.archivo_estado.parent.mkdir(parents=True, exist_ok=True)

    return errors
