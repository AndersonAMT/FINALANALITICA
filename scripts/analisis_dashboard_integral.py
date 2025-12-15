import pandas as pd
import numpy as np
import json
import os
import sys
sys.stdout.reconfigure(encoding='utf-8')

# ===============================
# 1. CARGA DE DATOS
# ===============================

df = pd.read_csv("outputs/datos_limpios.csv")

df["FECHA_PROCESO"] = pd.to_datetime(
    df["FECHA_PROCESO"],
    errors="coerce"
)
df = df.dropna(subset=["FECHA_PROCESO"])

# ===============================
# 2. INDICADORES GENERALES
# ===============================

total_ordenes = len(df)
proveedores_unicos = df["PROVEEDOR"].nunique()
monto_total = df["TOTAL"].sum()
monto_promedio = df["TOTAL"].mean()

periodo_inicio = df["FECHA_PROCESO"].min()
periodo_fin = df["FECHA_PROCESO"].max()

df["ANULADA"] = df["ESTADO_ORDEN_ELECTRONICA"].str.contains(
    "ANUL", na=False
)
porc_anuladas = df["ANULADA"].mean() * 100

# ===============================
# 3. CONCENTRACIÓN DE MERCADO
# ===============================

resumen_prov = (
    df.groupby("PROVEEDOR")["TOTAL"]
    .sum()
    .sort_values(ascending=False)
)

participacion = resumen_prov / resumen_prov.sum()
ihh = (participacion ** 2).sum() * 10000

nivel_ihh = (
    "No concentrado" if ihh < 1500 else
    "Moderadamente concentrado" if ihh < 2500 else
    "Altamente concentrado"
)

top5 = resumen_prov.head(5)

# ===============================
# 4. ANÁLISIS TEMPORAL
# ===============================

df["ANIO"] = df["FECHA_PROCESO"].dt.year
df["MES"] = df["FECHA_PROCESO"].dt.month

resumen_tiempo = (
    df.groupby(["ANIO", "MES"])["TOTAL"]
    .sum()
    .reset_index()
)

fin_anio = df[df["MES"].isin([11, 12])]
porc_fin_anio = fin_anio["TOTAL"].sum() / monto_total * 100

# ===============================
# 4.1 EVOLUCIÓN ANUAL DE COMPRAS (CORREGIDO)
# ===============================

resumen_anual = (
    df.groupby("ANIO")["TOTAL"]
    .sum()
    .reset_index()
    .sort_values("ANIO")
)

total_historico = resumen_anual["TOTAL"].sum()

resumen_anual["PORCENTAJE"] = (
    resumen_anual["TOTAL"] / total_historico * 100
)


# ===============================
# 5. ATÍPICOS
# ===============================

q1 = df["TOTAL"].quantile(0.25)
q3 = df["TOTAL"].quantile(0.75)
iqr = q3 - q1
lim_sup = q3 + 1.5 * iqr

atipicas = df[df["TOTAL"] > lim_sup]
prop_atipicas = len(atipicas) / len(df) * 100
# ===============================
# 5.1 CONCENTRACIÓN PASAJES VS PAQUETES (SOLUCIÓN REAL)
# ===============================

# Buscar columna descriptiva real
col_desc = None
for col in df.columns:
    if any(k in col.upper() for k in ["DESCRIP", "OBJETO", "DETALLE", "CONCEP"]):
        col_desc = col
        break

# Clasificación robusta
if col_desc:
    df["TIPO_COMPRA"] = np.select(
        [
            df[col_desc].str.contains("PAQUETE", case=False, na=False),
            df[col_desc].str.contains("PASAJ", case=False, na=False),
        ],
        [
            "Paquetes Aéreos",
            "Pasajes Aéreos"
        ],
        default="Pasajes Aéreos"
    )
else:
    # fallback explícito (para que NUNCA desaparezca la barra)
    df["TIPO_COMPRA"] = "Pasajes Aéreos"

resumen_tipo = (
    df.groupby("TIPO_COMPRA")["TOTAL"]
    .sum()
    .reindex(["Pasajes Aéreos", "Paquetes Aéreos"], fill_value=0)
    .reset_index()
)

total_tipo = resumen_tipo["TOTAL"].sum()

resumen_tipo["PORCENTAJE"] = np.where(
    total_tipo > 0,
    resumen_tipo["TOTAL"] / total_tipo * 100,
    0
)


# ===============================
# 6. GRÁFICOS (JSON LIMPIO)
# ===============================

graficos = {

    "top5": {
        "data": [{
            "type": "bar",
            "x": top5.index.astype(str).tolist(),
            "y": top5.values.tolist()
        }],
        "layout": {
            "title": "Top 5 Proveedores por Monto Contratado",
            "xaxis": {"title": "Proveedor"},
            "yaxis": {"title": "Monto (S/)"}
        }
    },

    "tiempo": {
        "data": [{
            "type": "scatter",
            "mode": "lines+markers",
            "x": resumen_tiempo["MES"].astype(str).tolist(),
            "y": resumen_tiempo["TOTAL"].tolist(),
            "text": resumen_tiempo["ANIO"].astype(str).tolist()
        }],
        "layout": {
            "title": "Evolución Temporal del Gasto",
            "xaxis": {"title": "Mes"},
            "yaxis": {"title": "Monto (S/)"}
        }
    },

    "box": {
        "data": [{
            "type": "box",
            "y": df["TOTAL"].dropna().tolist()
        }],
        "layout": {
            "title": "Distribución de Montos y Órdenes Atípicas"
        }
    },

"evolucion_anual": {
    "data": [{
        "type": "bar",
        "x": resumen_anual["ANIO"].astype(str).tolist(),
        "y": resumen_anual["TOTAL"].tolist(),
        "text": [
            f"{p:.2f}%" for p in resumen_anual["PORCENTAJE"]
        ],
        "textposition": "outside"
    }],
    "layout": {
        "title": "Evolución Anual del Gasto (Participación sobre el Total)",
        "xaxis": {"title": "Año"},
        "yaxis": {"title": "Monto Total (S/)"},
        "uniformtext": {"minsize": 10},
        "margin": {"t": 60}
    }
},

"concentracion_tipo": {
    "data": [{
        "type": "bar",
        "x": resumen_tipo["TIPO_COMPRA"].tolist(),
        "y": resumen_tipo["PORCENTAJE"].tolist(),
        "text": [
            f"{p:.2f}%" for p in resumen_tipo["PORCENTAJE"]
        ],
        "textposition": "outside",
        "marker": {
            "color": ["#1f77b4", "#ff7f0e"]
        }
    }],
    "layout": {
        "title": "Participación del Gasto por Tipo de Contratación",
        "xaxis": {"title": "Tipo de Contratación"},
        "yaxis": {
            "title": "Participación (%)",
            "range": [0, 100]
        },
        "margin": {"t": 70},
        "uniformtext": {"minsize": 12}
    }
}


}

# ===============================
# 7. EXPORTAR
# ===============================

os.makedirs("outputs", exist_ok=True)

with open("outputs/indicadores.json", "w", encoding="utf-8") as f:
    json.dump({
        "total_ordenes": total_ordenes,
        "proveedores_unicos": proveedores_unicos,
        "monto_total": round(monto_total, 2),
        "monto_promedio": round(monto_promedio, 2),
        "porc_anuladas": round(porc_anuladas, 2),
        "periodo_inicio": str(periodo_inicio.date()),
        "periodo_fin": str(periodo_fin.date()),
        "ihh": round(ihh, 2),
        "nivel_ihh": nivel_ihh,
        "porc_fin_anio": round(porc_fin_anio, 2),
        "prop_atipicas": round(prop_atipicas, 2)
    }, f, indent=4, ensure_ascii=False)

with open("outputs/graficos.json", "w", encoding="utf-8") as f:
    json.dump(graficos, f, indent=4, ensure_ascii=False)

print("✅ Análisis y gráficos generados correctamente")
