"""Statistical anomaly detection on homogeneous public procurement groups.

IMPORTANT: Statistical anomalies are exploratory signals for further review,
never proof of corruption, fraud, or illegality.
"""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import delete
from sqlalchemy.engine import Engine

from ingestion.logging_utils import get_logger
from warehouse.db import AnalyticsAnomalia, get_session_factory


class AnomalyDetector:
    """Computes explainable statistical outlier and concentration signals."""

    def __init__(self, engine: Engine, log_level: str = "INFO") -> None:
        self.engine = engine
        self.SessionFactory = get_session_factory(engine)
        self.logger = get_logger(__name__, log_level)

    def run_detection(self, run_id: str) -> int:
        query = """
            SELECT
                f.adjudicacion_id,
                f.ocid,
                f.monto_adjudicado,
                f.moneda,
                f.objeto_contractual,
                pr.tipo_procedimiento,
                e.entidad_key,
                e.nombre AS entidad_nombre,
                p.proveedor_key,
                p.razon_social AS proveedor_nombre
            FROM fact_adjudicaciones f
            JOIN dim_procedimientos pr ON f.procedimiento_id = pr.procedimiento_id
            LEFT JOIN dim_entidades e ON f.entidad_id = e.entidad_id
            LEFT JOIN dim_proveedores p ON f.proveedor_id = p.proveedor_id
            WHERE f.moneda = 'PEN' AND f.monto_adjudicado > 0
        """
        df = pd.read_sql(query, self.engine)
        if df.empty:
            return 0

        alerts: list[AnalyticsAnomalia] = []
        now = datetime.now(timezone.utc)

        # 1. Homogeneous group amount outliers (IQR + Robust Z-score / MAD on log10(monto))
        df["grupo"] = (
            df["objeto_contractual"].fillna("No especificado")
            + " | "
            + df["tipo_procedimiento"].fillna("No especificado")
        )
        for grupo, grp_df in df.groupby("grupo"):
            if len(grp_df) < 10:
                continue
            vals = grp_df["monto_adjudicado"].astype(float)
            log_vals = np.log10(vals)
            q1 = float(np.percentile(vals, 25))
            q3 = float(np.percentile(vals, 75))
            iqr = q3 - q1
            upper_iqr = q3 + 3.0 * iqr
            med_log = float(np.median(log_vals))
            mad_log = float(np.median(np.abs(log_vals - med_log)))
            if mad_log <= 1e-9:
                continue

            for idx, row in grp_df.iterrows():
                v = float(row["monto_adjudicado"])
                rz = 0.6745 * (np.log10(v) - med_log) / mad_log
                if v > upper_iqr and rz > 3.5:
                    med_pen = float(np.median(vals))
                    alerts.append(
                        AnalyticsAnomalia(
                            run_id=run_id,
                            indicador="Monto adjudicado atípico en grupo homogéneo",
                            tipo_entidad_afectada="adjudicacion",
                            registro_id=str(row["adjudicacion_id"]),
                            registro_nombre=f"{row['ocid']} ({row['proveedor_nombre'] or 'Proveedor N/D'})",
                            grupo_comparacion=str(grupo),
                            metodo="IQR (3x) + Z-score robusto (MAD log10)",
                            valor_observado=round(v, 2),
                            referencia_estadistica=round(med_pen, 2),
                            score_anomalia=round(float(rz), 2),
                            severidad="alta" if rz > 5.0 else "media",
                            explicacion=(
                                f"El monto adjudicado (S/ {v:,.2f}) supera significativamente la mediana "
                                f"del grupo comparable '{grupo}' (S/ {med_pen:,.2f}, Z-score robusto = {rz:.2f}). "
                                "Señal estadística para revisión de alcance o ítems."
                            ),
                            fecha_analisis=now,
                        )
                    )

        # 2. Supplier concentration within an entity
        ent_totals = (
            df.dropna(subset=["entidad_key", "proveedor_key"])
            .groupby(["entidad_key", "entidad_nombre"])
            .agg(ent_total=("monto_adjudicado", "sum"), ent_count=("adjudicacion_id", "count"))
            .reset_index()
        )
        sup_ent = (
            df.dropna(subset=["entidad_key", "proveedor_key"])
            .groupby(["entidad_key", "entidad_nombre", "proveedor_key", "proveedor_nombre"])
            .agg(sup_total=("monto_adjudicado", "sum"), sup_count=("adjudicacion_id", "count"))
            .reset_index()
            .merge(ent_totals, on=["entidad_key", "entidad_nombre"])
        )
        sup_ent["share_pct"] = (sup_ent["sup_total"] / sup_ent["ent_total"]) * 100.0
        high_conc = sup_ent[(sup_ent["ent_count"] >= 5) & (sup_ent["sup_count"] >= 2) & (sup_ent["share_pct"] >= 50.0)]
        for _, row in high_conc.iterrows():
            share = float(row["share_pct"])
            alerts.append(
                AnalyticsAnomalia(
                    run_id=run_id,
                    indicador="Concentración elevada de proveedor en entidad",
                    tipo_entidad_afectada="proveedor",
                    registro_id=str(row["proveedor_key"]),
                    registro_nombre=str(row["proveedor_nombre"] or row["proveedor_key"]),
                    grupo_comparacion=f"Entidad: {row['entidad_nombre']} ({int(row['ent_count'])} adjudicaciones)",
                    metodo="Participación porcentual sobre gasto adjudicado de la entidad",
                    valor_observado=round(share, 2),
                    referencia_estadistica=25.0,
                    score_anomalia=round(share / 25.0, 2),
                    severidad="alta" if share >= 75.0 else "media",
                    explicacion=(
                        f"El proveedor concentra el {share:.1f}% del monto adjudicado en la entidad "
                        f"'{row['entidad_nombre']}' ({int(row['sup_count'])} de {int(row['ent_count'])} adjudicaciones). "
                        "Requiere contexto técnico (ej. proveedor único, especialidad o convenio)."
                    ),
                    fecha_analisis=now,
                )
            )

        # 3. Entity market concentration (HHI)
        if not sup_ent.empty:
            sup_ent["sq_share"] = (sup_ent["sup_total"] / sup_ent["ent_total"]) ** 2
            hhi_df = (
                sup_ent.groupby(["entidad_key", "entidad_nombre", "ent_count", "ent_total"])
                .agg(hhi=("sq_share", "sum"), proveedores_unicos=("proveedor_key", "nunique"))
                .reset_index()
            )
            high_hhi = hhi_df[(hhi_df["ent_count"] >= 5) & (hhi_df["hhi"] >= 0.40)]
            for _, row in high_hhi.iterrows():
                hhi_val = float(row["hhi"])
                alerts.append(
                    AnalyticsAnomalia(
                        run_id=run_id,
                        indicador="Alta concentración de mercado en entidad (HHI)",
                        tipo_entidad_afectada="entidad",
                        registro_id=str(row["entidad_key"]),
                        registro_nombre=str(row["entidad_nombre"] or row["entidad_key"]),
                        grupo_comparacion=f"Entidades con >= 5 adjudicaciones ({int(row['proveedores_unicos'])} proveedores)",
                        metodo="Índice Herfindahl-Hirschman (HHI, escala 0 a 1)",
                        valor_observado=round(hhi_val, 3),
                        referencia_estadistica=0.25,
                        score_anomalia=round(hhi_val / 0.25, 2),
                        severidad="alta" if hhi_val >= 0.65 else "media",
                        explicacion=(
                            f"La entidad presenta un HHI de {hhi_val:.3f} en {int(row['ent_count'])} adjudicaciones "
                            f"distribuidas entre {int(row['proveedores_unicos'])} proveedores. "
                            "Un HHI >= 0.25 indica mercado concentrado estadísticamente."
                        ),
                        fecha_analisis=now,
                    )
                )

        # Keep top 500 alerts sorted by severity/score to avoid flooding
        alerts.sort(key=lambda a: a.score_anomalia, reverse=True)
        alerts = alerts[:500]

        with self.SessionFactory() as session:
            session.execute(delete(AnalyticsAnomalia))
            session.add_all(alerts)
            session.commit()

        self.logger.info(
            "Anomaly detection completed",
            extra={"extra_fields": {"run_id": run_id, "alerts_generated": len(alerts)}},
        )
        return len(alerts)
