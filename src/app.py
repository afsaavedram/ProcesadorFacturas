from __future__ import annotations

from .config_manager import (
    ConfigError,
    load_config,
    update_config_paths,
    validate_runtime_paths,
)
from .logger_manager import build_logger
from .processor import process_invoices
from .ui_helpers import (
    ask_for_excel_file,
    ask_for_folder,
    show_error,
    show_info,
    show_text_dialog,
    show_warning,
)


def _ensure_interactive_paths() -> bool:
    try:
        config = load_config()
        runtime_errors = validate_runtime_paths(config)
        if not runtime_errors:
            return True
    except ConfigError:
        pass

    show_warning(
        "Configuración requerida",
        "Debes seleccionar la carpeta de facturas y el archivo Excel.",
    )

    carpeta = ask_for_folder("Selecciona la carpeta de facturas PDF")
    if not carpeta:
        show_error("Proceso cancelado", "No se seleccionó la carpeta de facturas.")
        return False

    excel = ask_for_excel_file("Selecciona el archivo Excel de registro")
    if not excel:
        show_error("Proceso cancelado", "No se seleccionó el archivo Excel.")
        return False

    update_config_paths(carpeta, excel)
    return True


def _build_summary(result) -> str:
    lines = [
        "Proceso finalizado",
        "",
        f"PDFs encontrados       : {result.pdfs_encontrados}",
        f"Facturas extraídas     : {result.facturas_extraidas}",
        f"Facturas vigentes      : {result.facturas_vigentes}",
        f"Filas escritas en Excel: {result.filas_escritas}",
        f"Advertencias           : {result.advertencias_count}",
        f"Errores                : {result.errores_count}",
    ]

    if result.advertencias:
        lines.append("")
        lines.append("Advertencias:")
        lines.extend([f"- {w}" for w in result.advertencias])

    if result.errores:
        lines.append("")
        lines.append("Errores:")
        lines.extend([f"- {e}" for e in result.errores])

    return "\n".join(lines)


def run(*, full_rebuild: bool = False) -> int:
    if not _ensure_interactive_paths():
        return 1

    try:
        config = load_config()
    except ConfigError as exc:
        show_error("Error de configuración", str(exc))
        return 1

    logger = build_logger(config.directorio_logs, config.log_level)
    logger.info("Proyecto raíz: %s", config.project_root)
    logger.info("Carpeta facturas: %s", config.carpeta_facturas)
    logger.info("Archivo Excel: %s", config.archivo_excel)
    logger.info("Archivo de estado: %s", config.archivo_estado)
    logger.info("Full rebuild recibido: %s", full_rebuild)

    if full_rebuild:
        logger.warning("Ejecutando FULL REBUILD (modo técnico/developer)")

    runtime_errors = validate_runtime_paths(config)
    if runtime_errors:
        for err in runtime_errors:
            logger.error(err)
        show_text_dialog("Error de rutas", "\n".join(runtime_errors))
        return 1

    result = process_invoices(config, logger, full_rebuild=full_rebuild)

    print("\n================ RESUMEN ================")
    print(f"PDFs encontrados       : {result.pdfs_encontrados}")
    print(f"Facturas extraídas     : {result.facturas_extraidas}")
    print(f"Facturas vigentes      : {result.facturas_vigentes}")
    print(f"Filas escritas en Excel: {result.filas_escritas}")
    print(f"Advertencias           : {result.advertencias_count}")
    print(f"Errores                : {result.errores_count}")
    print("=========================================\n")

    summary = _build_summary(result)

    if result.errores:
        show_text_dialog("Procesamiento finalizado con errores", summary)
        return 1

    if result.advertencias:
        show_text_dialog("Procesamiento finalizado con advertencias", summary)
        return 0

    show_info("Procesamiento finalizado correctamente", summary)
    return 0
