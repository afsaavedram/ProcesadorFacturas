# Procesador de Facturas

Herramienta local para procesar facturas PDF y registrar la información en un archivo Excel.

---

## ¿Qué hace este programa?

Este programa:

- busca archivos PDF de facturas en una carpeta (incluyendo subcarpetas),
- extrae la información principal de cada factura,
- registra o actualiza la información en el Excel,
- y muestra un resumen al finalizar.

---

## ¿Cómo se usa?

1. Asegúrate de tener el archivo Excel **cerrado**.
2. Ejecuta `ProcesadorFacturas.exe`.
3. Si es la primera vez, el programa te pedirá:
   - la carpeta donde están las facturas PDF
   - el archivo Excel de registro
4. Espera a que termine.
5. Revisa el mensaje final.

---

## Reglas de uso importantes

### 1. El archivo Excel debe estar cerrado
Si el archivo Excel está abierto, el programa no procesará ningún documento.

### 2. Si eliminas un PDF de la carpeta
Si eliminas un PDF de la carpeta, también debes eliminar manualmente sus líneas en Excel si quieres que el archivo quede consistente.

> El modo normal del programa **no elimina automáticamente** registros del Excel por PDFs faltantes.

### 3. Si borras filas del Excel pero el PDF sigue existiendo
Si borras filas manualmente del Excel y el PDF correspondiente todavía existe en la carpeta, el programa volverá a agregar esas filas al ejecutarse.

### 4. Se procesan subcarpetas
El programa busca PDFs tanto en la carpeta principal como en sus subcarpetas.

### 5. Columna Estado
El programa registra automáticamente el valor `Activo` en la columna `Estado`.

---

## Recomendaciones para trabajar con el Excel

- Sí puedes aplicar filtros.
- Sí puedes ordenar la tabla completa.
- **No** ordenes solo una columna aislada.
- **No** cambies los nombres de los encabezados si no te lo indica el soporte técnico.

---

## Estructura del paquete

La carpeta del programa incluye:

- `ProcesadorFacturas.exe`
- `config/`
- `data/`
- `logs/`
- este `README.md`

> **No muevas ni elimines** estas carpetas internas.

---

## Soporte técnico

Si el programa muestra advertencias o errores:

1. toma una captura del mensaje,
2. y comparte también el archivo más reciente dentro de la carpeta `logs/`.


### Modo técnico de reconstrucción total:

Desde la raíz del proyecto:
python main.py --rebuild

Desde la carpeta del ejecutable:
ProcesadorFacturas.exe --rebuild

Este modo solo debe ser usado por soporte técnico o developer.
No está previsto para usuario final.