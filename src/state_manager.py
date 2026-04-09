from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import InvoiceData, LineItem


def load_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {"files": {}, "active_by_invoice": {}}

    try:
        return json.loads(state_path.read_text(encoding="utf-8"))
    except Exception:
        return {"files": {}, "active_by_invoice": {}}


def save_state(state_path: Path, state: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def get_relative_key(base_dir: Path, file_path: Path) -> str:
    return file_path.resolve().relative_to(base_dir.resolve()).as_posix()


def build_fingerprint(file_path: Path) -> dict[str, Any]:
    stat = file_path.stat()
    return {
        "modified_time": stat.st_mtime,
        "created_time": stat.st_ctime,
        "size": stat.st_size,
    }


def has_file_changed(file_path: Path, saved_record: dict[str, Any] | None) -> bool:
    if saved_record is None:
        return True

    current = build_fingerprint(file_path)

    return current.get("modified_time") != saved_record.get(
        "modified_time"
    ) or current.get("size") != saved_record.get("size")


def serialize_invoice(invoice: InvoiceData, base_dir: Path) -> dict[str, Any]:
    rel_key = get_relative_key(base_dir, invoice.source_file)
    fingerprint = build_fingerprint(invoice.source_file)

    line_items = []
    line_keys = []

    for item in invoice.line_items:
        line_items.append(
            {
                "cod_principal": item.cod_principal,
                "cant": item.cant,
                "descripcion": item.descripcion,
                "precio_unit": item.precio_unit,
                "precio_total": item.precio_total,
            }
        )
        line_keys.append(
            f"{invoice.factura_no}|{item.cod_principal}|{invoice.source_file.name}|{item.descripcion}"
        )

    return {
        "rel_path": rel_key,
        "nombre_pdf": invoice.source_file.name,
        "factura_no": invoice.factura_no,
        "fecha_emision": invoice.fecha_emision,
        "observacion": invoice.observacion,
        "lugar_venta": invoice.lugar_venta,
        "numero_autorizacion": invoice.numero_autorizacion,
        "line_items": line_items,
        "line_keys": line_keys,
        "line_count": len(line_items),
        "modified_time": fingerprint["modified_time"],
        "created_time": fingerprint["created_time"],
        "size": fingerprint["size"],
    }


def deserialize_invoice(record: dict[str, Any], base_dir: Path) -> InvoiceData:
    rel_path = record["rel_path"]
    source_file = (base_dir / rel_path).resolve()

    line_items = [
        LineItem(
            cod_principal=str(item["cod_principal"]),
            cant=float(item["cant"]),
            descripcion=str(item["descripcion"]),
            precio_unit=float(item["precio_unit"]),
            precio_total=float(item["precio_total"]),
        )
        for item in record.get("line_items", [])
    ]

    return InvoiceData(
        source_file=source_file,
        factura_no=str(record["factura_no"]),
        fecha_emision=str(record["fecha_emision"]),
        observacion=str(record.get("observacion", "")),
        lugar_venta=str(record.get("lugar_venta", "")),
        numero_autorizacion=str(record.get("numero_autorizacion", "")),
        line_items=line_items,
        full_text="",
    )


def choose_active_by_invoice(
    file_records: dict[str, dict[str, Any]],
    criterio: str,
) -> dict[str, str]:
    grouped: dict[str, list[tuple[str, dict[str, Any]]]] = {}

    for rel_key, record in file_records.items():
        factura_no = str(record["factura_no"])
        grouped.setdefault(factura_no, []).append((rel_key, record))

    active: dict[str, str] = {}

    for factura_no, candidates in grouped.items():
        if criterio == "created_datetime":
            selected = max(
                candidates, key=lambda pair: float(pair[1].get("created_time", 0))
            )
        else:
            selected = max(
                candidates, key=lambda pair: float(pair[1].get("modified_time", 0))
            )

        active[factura_no] = selected[0]

    return active
