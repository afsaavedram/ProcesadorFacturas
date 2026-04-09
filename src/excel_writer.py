from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter, range_boundaries
from openpyxl.workbook.workbook import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from .models import InvoiceData, LineItem


class ExcelWriteError(Exception):
    pass


def probe_excel_write_access(excel_path: Path) -> None:
    try:
        with open(excel_path, "r+b"):
            pass
    except PermissionError as exc:
        raise ExcelWriteError(
            f"El archivo Excel está abierto o bloqueado y no se puede procesar: {excel_path}"
        ) from exc
    except FileNotFoundError as exc:
        raise ExcelWriteError(f"No se encontró el archivo Excel: {excel_path}") from exc


class ExcelWriter:
    def __init__(
        self,
        excel_path: Path,
        sheet_name: str,
        table_name: str,
        columns_map: dict[str, str],
        valor_estado_activo: str,
    ) -> None:
        self.excel_path = excel_path
        self.sheet_name = sheet_name
        self.table_name = table_name
        self.columns_map = columns_map
        self.valor_estado_activo = valor_estado_activo
        self.workbook: Workbook | None = None
        self.worksheet: Worksheet | None = None
        self.header_to_index: dict[str, int] = {}

    def _wb(self) -> Workbook:
        if self.workbook is None:
            raise ExcelWriteError("El workbook no está abierto.")
        return self.workbook

    def _ws(self) -> Worksheet:
        if self.worksheet is None:
            raise ExcelWriteError("La worksheet no está abierta.")
        return self.worksheet

    def _build_row_key(
        self,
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

    def open(self) -> None:
        try:
            self.workbook = load_workbook(self.excel_path)
        except PermissionError as exc:
            raise ExcelWriteError(
                f"No se pudo abrir el Excel. Verifica que no esté abierto o bloqueado: {self.excel_path}"
            ) from exc

        wb = self._wb()

        if self.sheet_name not in wb.sheetnames:
            raise ExcelWriteError(f"La hoja '{self.sheet_name}' no existe en el Excel.")

        self.worksheet = wb[self.sheet_name]
        self._read_headers()

    def _read_headers(self) -> None:
        ws = self._ws()

        headers: list[str] = []
        for cell in ws[1]:
            value = cell.value
            headers.append("" if value is None else str(value).strip())

        self.header_to_index = {
            header: idx + 1 for idx, header in enumerate(headers) if header
        }

        required_headers = list(self.columns_map.values())
        missing = [h for h in required_headers if h not in self.header_to_index]

        if missing:
            raise ExcelWriteError(
                f"Faltan encabezados requeridos en la fila 1 del Excel: {missing}"
            )

    def delete_rows_by_invoice_and_pdf(self, factura_no: str, nombre_pdf: str) -> int:
        ws = self._ws()

        factura_col = self.header_to_index[self.columns_map["factura_no"]]
        nombre_pdf_col = self.header_to_index[self.columns_map["nombre_pdf"]]

        deleted = 0
        for row_idx in range(ws.max_row, 1, -1):
            factura_val = ws.cell(row=row_idx, column=factura_col).value
            pdf_val = ws.cell(row=row_idx, column=nombre_pdf_col).value

            if factura_val is None or pdf_val is None:
                continue

            if (
                str(factura_val).strip() == factura_no
                and str(pdf_val).strip() == nombre_pdf
            ):
                ws.delete_rows(row_idx, 1)
                deleted += 1

        if deleted:
            self._update_table_ref()

        return deleted

    def append_invoice(self, invoice: InvoiceData) -> int:
        rows_written = 0
        for item in invoice.line_items:
            self.append_line_item(invoice, item)
            rows_written += 1
        return rows_written

    def append_line_item(self, invoice: InvoiceData, item: LineItem) -> None:
        ws = self._ws()

        fecha_dt = datetime.strptime(invoice.fecha_emision, "%d/%m/%Y").date()

        headers: list[str] = []
        for cell in ws[1]:
            headers.append("" if cell.value is None else str(cell.value))

        row_data: dict[str, Any] = {header: None for header in headers if header}

        row_data[self.columns_map["nombre_pdf"]] = invoice.source_file.name
        row_data[self.columns_map["factura_no"]] = invoice.factura_no
        row_data[self.columns_map["fecha_emision"]] = fecha_dt
        row_data[self.columns_map["cod_principal"]] = item.cod_principal
        row_data[self.columns_map["cant"]] = item.cant
        row_data[self.columns_map["descripcion"]] = item.descripcion
        row_data[self.columns_map["precio_unit"]] = item.precio_unit
        row_data[self.columns_map["precio_total"]] = item.precio_total
        row_data[self.columns_map["observacion"]] = invoice.observacion
        row_data[self.columns_map["lugar_venta"]] = invoice.lugar_venta
        row_data[self.columns_map["numero_autorizacion"]] = invoice.numero_autorizacion
        row_data[self.columns_map["estado"]] = self.valor_estado_activo

        ordered_values = [row_data.get(header, None) for header in headers if header]
        ws.append(ordered_values)
        self._update_table_ref()

    def get_existing_row_keys(self) -> set[str]:
        ws = self._ws()

        nombre_pdf_col = self.header_to_index[self.columns_map["nombre_pdf"]]
        factura_col = self.header_to_index[self.columns_map["factura_no"]]
        cod_col = self.header_to_index[self.columns_map["cod_principal"]]
        desc_col = self.header_to_index[self.columns_map["descripcion"]]

        keys: set[str] = set()

        for row_idx in range(2, ws.max_row + 1):
            nombre_pdf_val = ws.cell(row=row_idx, column=nombre_pdf_col).value
            factura_val = ws.cell(row=row_idx, column=factura_col).value
            cod_val = ws.cell(row=row_idx, column=cod_col).value
            desc_val = ws.cell(row=row_idx, column=desc_col).value

            if (
                nombre_pdf_val is None
                or factura_val is None
                or cod_val is None
                or desc_val is None
            ):
                continue

            key = self._build_row_key(
                str(nombre_pdf_val),
                str(factura_val),
                str(cod_val),
                str(desc_val),
            )
            keys.add(key)

        return keys

    def _update_table_ref(self) -> None:
        ws = self._ws()

        tables = ws.tables
        if self.table_name not in tables:
            return

        table = tables[self.table_name]
        if not table.ref:
            return

        bounds = range_boundaries(table.ref)
        if len(bounds) != 4:
            raise ExcelWriteError(
                f"No se pudo interpretar correctamente el rango de la tabla: {table.ref}"
            )

        min_col, min_row, max_col, _ = bounds

        if min_col is None or min_row is None or max_col is None:
            raise ExcelWriteError(
                f"El rango de la tabla contiene valores inválidos: {table.ref}"
            )

        max_row = max(ws.max_row, min_row)

        new_ref = (
            f"{get_column_letter(min_col)}{min_row}:"
            f"{get_column_letter(max_col)}{max_row}"
        )
        table.ref = new_ref

    def save(self) -> None:
        wb = self._wb()

        try:
            wb.save(self.excel_path)
        except PermissionError as exc:
            raise ExcelWriteError(
                f"No se pudo guardar el Excel. Verifica que no esté abierto o bloqueado: {self.excel_path}"
            ) from exc

    def close(self) -> None:
        if self.workbook is not None:
            self.workbook.close()
