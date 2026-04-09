from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from .excel_writer import ExcelWriteError, ExcelWriter, probe_excel_write_access
from .file_scanner import scan_pdf_files
from .models import AppConfig, ProcessResult
from .pdf_extractor import PDFExtractionError, extract_invoice_data
from .state_manager import (
    choose_active_by_invoice,
    deserialize_invoice,
    get_relative_key,
    has_file_changed,
    load_state,
    save_state,
    serialize_invoice,
)


def _build_row_key(
    nombre_pdf: str,
    factura_no: str,
    cod_principal: str,
    descripcion: str,
) -> str:
    return "||".join(
        [
            str(nombre_pdf).strip().lower(),
            str(factura_no).strip().lower(),
            str(cod_principal).strip().lower(),
            str(descripcion).strip().lower(),
        ]
    )


def _format_invoice_list(invoice_numbers: set[str]) -> str:
    """
    Devuelve una lista vertical simple de facturas, una por línea.
    """
    if not invoice_numbers:
        return ""

    lines = ["Facturas afectadas:\n"]
    lines.extend(sorted(invoice_numbers))
    return "\n".join(lines)


def process_invoices(
    config: AppConfig,
    logger: logging.Logger,
    *,
    full_rebuild: bool = False,
) -> ProcessResult:
    result = ProcessResult()

    # PRE-CHECK: si el Excel está abierto/bloqueado, abortar TODO
    try:
        probe_excel_write_access(config.archivo_excel)
    except ExcelWriteError as exc:
        msg = str(exc)
        result.errores.append(msg)
        logger.error(msg)
        return result

    pdf_files = scan_pdf_files(
        base_dir=config.carpeta_facturas,
        recursive=config.procesar_subcarpetas,
    )
    result.pdfs_encontrados = len(pdf_files)
    logger.info("PDFs encontrados: %s", result.pdfs_encontrados)

    state = load_state(config.archivo_estado)
    previous_files: dict[str, dict[str, Any]] = state.get("files", {})
    previous_active: dict[str, str] = state.get("active_by_invoice", {})

    current_file_records: dict[str, dict[str, Any]] = {}
    changed_rel_keys: set[str] = set()

    for pdf_path in pdf_files:
        rel_key = get_relative_key(config.carpeta_facturas, pdf_path)
        saved_record = previous_files.get(rel_key)

        should_extract = full_rebuild or has_file_changed(pdf_path, saved_record)

        if should_extract:
            try:
                invoice = extract_invoice_data(pdf_path)
                record = serialize_invoice(invoice, config.carpeta_facturas)
                current_file_records[rel_key] = record
                changed_rel_keys.add(rel_key)
                result.facturas_extraidas += 1

                logger.info(
                    "Factura extraída: archivo=%s | factura_no=%s | lineas=%s",
                    pdf_path.name,
                    invoice.factura_no,
                    len(invoice.line_items),
                )

            except PDFExtractionError as exc:
                msg = str(exc)
                result.advertencias.append(msg)
                logger.warning(msg)

                if not full_rebuild and saved_record is not None:
                    current_file_records[rel_key] = saved_record

            except Exception as exc:
                msg = f"Error inesperado procesando {pdf_path.name}: {exc}"
                result.errores.append(msg)
                logger.exception(msg)

                if not full_rebuild and saved_record is not None:
                    current_file_records[rel_key] = saved_record

        else:
            if saved_record is not None:
                current_file_records[rel_key] = saved_record

    current_active = choose_active_by_invoice(
        current_file_records,
        config.criterio_factura_vigente,
    )

    result.facturas_vigentes = len(current_active)
    logger.info("Facturas vigentes seleccionadas: %s", result.facturas_vigentes)

    affected_invoices: set[str] = set()

    if full_rebuild:
        affected_invoices = set(previous_active.keys()) | set(current_active.keys())
    else:
        for factura_no, rel_key in current_active.items():
            prev_rel_key = previous_active.get(factura_no)

            if prev_rel_key != rel_key:
                affected_invoices.add(factura_no)
            elif rel_key in changed_rel_keys:
                affected_invoices.add(factura_no)

        removed_invoices = set(previous_active.keys()) - set(current_active.keys())
        if removed_invoices:
            invoice_block = _format_invoice_list(removed_invoices)

            msg = (
                "Se detectaron facturas que ya no tienen PDF visible en la carpeta actual, "
                "pero NO se eliminarán del Excel en modo incremental.\n"
                "Si el usuario eliminó el PDF, también debe eliminar manualmente sus líneas en Excel.\n\n"
                f"{invoice_block}"
            )
            result.advertencias.append(msg)
            logger.warning(msg)

    writer = ExcelWriter(
        excel_path=config.archivo_excel,
        sheet_name=config.hoja_excel,
        table_name=config.tabla_excel,
        columns_map=config.columns,
        valor_estado_activo=config.valor_estado_activo,
    )

    try:
        writer.open()

        # 1) Actualización normal de facturas cambiadas
        for factura_no in sorted(affected_invoices):
            prev_rel_key = previous_active.get(factura_no)
            new_rel_key = current_active.get(factura_no)

            if prev_rel_key:
                prev_pdf_name = Path(prev_rel_key).name
                deleted = writer.delete_rows_by_invoice_and_pdf(
                    factura_no,
                    prev_pdf_name,
                )
                if deleted:
                    logger.info(
                        "Filas antiguas eliminadas para factura %s y PDF %s: %s",
                        factura_no,
                        prev_pdf_name,
                        deleted,
                    )

            if new_rel_key:
                invoice = deserialize_invoice(
                    current_file_records[new_rel_key],
                    config.carpeta_facturas,
                )

                current_pdf_name = invoice.source_file.name
                deleted_current = writer.delete_rows_by_invoice_and_pdf(
                    factura_no,
                    current_pdf_name,
                )
                if deleted_current:
                    logger.info(
                        "Filas previas del mismo PDF eliminadas para factura %s y PDF %s: %s",
                        factura_no,
                        current_pdf_name,
                        deleted_current,
                    )

                written = writer.append_invoice(invoice)
                result.filas_escritas += written
                logger.info(
                    "Filas escritas para factura %s desde PDF %s: %s",
                    factura_no,
                    current_pdf_name,
                    written,
                )

        # 2) Reconciliación ligera
        existing_keys = writer.get_existing_row_keys()

        expected_rows: dict[str, tuple[Any, Any]] = {}

        for factura_no, rel_key in current_active.items():
            record = current_file_records.get(rel_key)
            if not record:
                continue

            invoice = deserialize_invoice(record, config.carpeta_facturas)

            for item in invoice.line_items:
                row_key = _build_row_key(
                    invoice.source_file.name,
                    invoice.factura_no,
                    item.cod_principal,
                    item.descripcion,
                )
                expected_rows[row_key] = (invoice, item)

        missing_keys = set(expected_rows.keys()) - existing_keys

        if missing_keys:
            logger.info(
                "Se detectaron %s filas faltantes en Excel para PDFs existentes. Se reinsertarán.",
                len(missing_keys),
            )

        for row_key in sorted(missing_keys):
            invoice, item = expected_rows[row_key]
            writer.append_line_item(invoice, item)
            result.filas_escritas += 1

            logger.info(
                "Fila reconciliada desde estado: factura=%s | pdf=%s | cod=%s",
                invoice.factura_no,
                invoice.source_file.name,
                item.cod_principal,
            )

        if not affected_invoices and not missing_keys:
            logger.info(
                "No hubo cambios ni filas faltantes. Excel ya estaba consistente."
            )

        writer.save()
        logger.info("Excel actualizado correctamente: %s", config.archivo_excel)

    except ExcelWriteError as exc:
        msg = str(exc)
        result.errores.append(msg)
        logger.error(msg)
    except Exception as exc:
        msg = f"Error inesperado actualizando Excel: {exc}"
        result.errores.append(msg)
        logger.exception(msg)
    finally:
        writer.close()

    save_state(
        config.archivo_estado,
        {
            "files": current_file_records,
            "active_by_invoice": current_active,
        },
    )

    return result
