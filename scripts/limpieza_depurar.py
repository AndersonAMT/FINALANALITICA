import pandas as pd
import glob
import os
import re
import unicodedata

# =====================================================
# 1. CONFIGURACIÓN Y CARGA DE ARCHIVOS
# =====================================================

ruta_datos = "datos/"
archivos = glob.glob(os.path.join(ruta_datos, "ReportePCServicios*.csv"))

if not archivos:
    raise FileNotFoundError(
        "No se encontraron archivos ReportePCServicios*.csv en la carpeta datos/"
    )

def normalizar_columna(col):
    col = str(col).strip().upper()
    col = unicodedata.normalize("NFKD", col).encode("ASCII", "ignore").decode("ASCII")
    col = re.sub(r"[^A-Z0-9_]", "_", col)
    col = re.sub(r"_+", "_", col).strip("_")
    return col

lista_df = []

for archivo in archivos:
    nombre = os.path.basename(archivo)

    # Extraer AAAAMM
    match = re.search(r"(\d{6})", nombre)
    if not match:
        print("No se pudo extraer periodo del archivo:", nombre)
        continue

    anio = int(match.group(1)[:4])
    mes = int(match.group(1)[4:6])

    # Leer CSV de forma robusta
    df = None
    for encoding in ["utf-8", "latin-1"]:
        for sep in [";", ","]:
            try:
                df = pd.read_csv(archivo, sep=sep, dtype=str, encoding=encoding)
                break
            except Exception:
                df = None
        if df is not None:
            break

    if df is None:
        print("No se pudo leer el archivo:", nombre)
        continue

    # Normalizar columnas
    df.columns = [normalizar_columna(c) for c in df.columns]

    # Asegurar columnas mínimas
    columnas_minimas = [
        "FECHA_PROCESO",
        "RUC_PROVEEDOR",
        "PROVEEDOR",
        "RUC_ENTIDAD",
        "ENTIDAD",
        "ORDEN_ELECTRONICA",
        "ORDEN_ELECTRONICA_GENERADA",
        "ESTADO_ORDEN_ELECTRONICA",
        "ESTADO_ORDEN_ELECTRONICO",
        "FECHA_ULTIMO_ESTADO",
        "TOTAL",
        "ORDEN_PUBLICADA",
        "ACUERDO_MARCO"
    ]

    for col in columnas_minimas:
        if col not in df.columns:
            df[col] = pd.NA

    df["ANIO"] = anio
    df["MES"] = mes

    lista_df.append(df)

# Unir todos los meses
df = pd.concat(lista_df, ignore_index=True)
print("Total de registros cargados:", len(df))

# =====================================================
# 2. UNIFICAR COLUMNA DE ESTADO
# =====================================================

df["ESTADO_ORDEN_ELECTRONICA"] = df["ESTADO_ORDEN_ELECTRONICA"].fillna(
    df["ESTADO_ORDEN_ELECTRONICO"]
)

df = df.drop(columns=["ESTADO_ORDEN_ELECTRONICO"], errors="ignore")

# =====================================================
# 3. LIMPIEZA DE FECHAS
# =====================================================

df["FECHA_PROCESO"] = pd.to_datetime(df["FECHA_PROCESO"], errors="coerce")
df["FECHA_ULTIMO_ESTADO"] = pd.to_datetime(df["FECHA_ULTIMO_ESTADO"], errors="coerce")

# =====================================================
# 4. LIMPIEZA ROBUSTA DE MONTOS
# =====================================================

df["TOTAL"] = (
    df["TOTAL"]
    .str.replace("S/", "", regex=False)
    .str.replace("s/", "", regex=False)
    .str.replace(" ", "", regex=False)
    .str.replace(".", "", regex=False)
    .str.replace(",", ".", regex=False)
)

df["TOTAL"] = pd.to_numeric(df["TOTAL"], errors="coerce")

print("TOTAL nulos tras conversion:", df["TOTAL"].isna().sum())

df = df.dropna(subset=["TOTAL"])
df = df[df["TOTAL"] > 0]

print("Registros tras limpiar TOTAL:", len(df))

# =====================================================
# 5. NORMALIZACIÓN DE TEXTOS
# =====================================================

for col in ["PROVEEDOR", "ENTIDAD", "ESTADO_ORDEN_ELECTRONICA", "ACUERDO_MARCO"]:
    df[col] = df[col].astype(str).str.upper().str.strip()

# =====================================================
# 6. CONTROL DE DUPLICADOS
# =====================================================

print("ORDEN_ELECTRONICA nulos:", df["ORDEN_ELECTRONICA"].isna().sum())

df = df.dropna(subset=["ORDEN_ELECTRONICA"])
df = df.drop_duplicates(subset=["ORDEN_ELECTRONICA", "FECHA_PROCESO"])

print("Registros tras eliminar duplicados:", len(df))

# =====================================================
# 7. EXPLORACIÓN DE ESTADOS
# =====================================================

print("Estados reales encontrados:")
print(df["ESTADO_ORDEN_ELECTRONICA"].value_counts())

# =====================================================
# 8. VALIDACIÓN FINAL
# =====================================================

print("Resumen final del DataFrame:")
print(df.info())
print("FILAS FINALES:", len(df))

# =====================================================
# 9. EXPORTAR
# =====================================================

os.makedirs("outputs", exist_ok=True)
df.to_csv("outputs/datos_limpios.csv", index=False)

print("Archivo outputs/datos_limpios.csv generado correctamente")
