from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class LineItem:
    cod_principal: str
    cant: float
    descripcion: str
    precio_unit: float
    precio_total: float


@dataclass
class InvoiceData:
    source_file: Path
    factura_no: str
    fecha_emision: str  # dd/mm/yyyy
    observacion: str
    lugar_venta: str
    numero_autorizacion: str
    line_items: list[LineItem] = field(default_factory=list)
    full_text: str = ""


@dataclass
class AppConfig:
    project_root: Path
    carpeta_facturas: Path
    archivo_excel: Path
    directorio_logs: Path
    archivo_estado: Path
    hoja_excel: str
    tabla_excel: str
    procesar_subcarpetas: bool
    criterio_factura_vigente: str
    processing_mode: str
    valor_estado_activo: str
    columns: dict[str, str]
    log_level: str


@dataclass
class ProcessResult:
    pdfs_encontrados: int = 0
    facturas_extraidas: int = 0
    facturas_vigentes: int = 0
    filas_escritas: int = 0
    errores: list[str] = field(default_factory=list)
    advertencias: list[str] = field(default_factory=list)

    @property
    def errores_count(self) -> int:
        return len(self.errores)

    @property
    def advertencias_count(self) -> int:
        return len(self.advertencias)
