"""Idempotent Silver -> Data Warehouse (PostgreSQL/SQLite) loader and Gold Parquet exporter."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

import pandas as pd
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ingestion.logging_utils import get_logger
from ingestion.storage import DataLakeStorage
from warehouse.db import (
    DimEntidades,
    DimProcedimientos,
    DimProveedores,
    DimTiempo,
    DimUbicacion,
    FactAdjudicaciones,
    FactContratos,
    get_session_factory,
    init_warehouse_schema,
)


def _to_date(val: Any) -> date | None:
    if val is None or pd.isna(val):
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    dt = pd.to_datetime(val, errors="coerce")
    return dt.date() if pd.notna(dt) else None


def _to_datetime(val: Any) -> datetime | None:
    if val is None or pd.isna(val):
        return None
    dt = pd.to_datetime(val, errors="coerce")
    return dt.to_pydatetime() if pd.notna(dt) else None


def _clean_str(val: Any, max_len: int | None = None) -> str | None:
    if val is None or pd.isna(val):
        return None
    s = str(val).strip()
    if not s or s.lower() in {"nan", "none", "null"}:
        return None
    return s[:max_len] if max_len else s


class WarehouseLoader:
    """Loads Silver Parquet datasets idempotently into the dimensional Data Warehouse."""

    def __init__(self, storage: DataLakeStorage, engine: Engine, log_level: str = "INFO") -> None:
        self.storage = storage
        self.engine = init_warehouse_schema(engine)
        self.SessionFactory = get_session_factory(self.engine)
        self.logger = get_logger(__name__, log_level)

    def load_all_silver(self, source: str, year: int, month: int, run_id: str) -> dict[str, int]:
        """Load CONOSCE entities + OCDS monthly Silver Parquet tables into the DW."""
        stats = {"rows_inserted": 0, "rows_updated": 0, "rows_processed": 0}
        prefix = f"ocds/{source}/{year}/{month:02d}"

        with self.SessionFactory() as session:
            # 1. Load CONOSCE entities first (authoritative geographic & RUC reference)
            if self.storage.exists("silver", "conosce/entidades_contratantes.parquet"):
                ent_conosce = self.storage.read_parquet("silver", "conosce/entidades_contratantes.parquet")
                ins, upd = self._upsert_entidades(session, ent_conosce)
                stats["rows_inserted"] += ins
                stats["rows_updated"] += upd
                stats["rows_processed"] += len(ent_conosce)

            # 2. Load OCDS entities
            if self.storage.exists("silver", f"{prefix}/entidades.parquet"):
                ent_ocds = self.storage.read_parquet("silver", f"{prefix}/entidades.parquet")
                ins, upd = self._upsert_entidades(session, ent_ocds)
                stats["rows_inserted"] += ins
                stats["rows_updated"] += upd
                stats["rows_processed"] += len(ent_ocds)

            # 3. Load Proveedores
            if self.storage.exists("silver", f"{prefix}/proveedores.parquet"):
                prov_df = self.storage.read_parquet("silver", f"{prefix}/proveedores.parquet")
                ins, upd = self._upsert_proveedores(session, prov_df)
                stats["rows_inserted"] += ins
                stats["rows_updated"] += upd
                stats["rows_processed"] += len(prov_df)

            if self.storage.exists("silver", "conosce/sanciones_resumen.parquet"):
                sanc_df = self.storage.read_parquet("silver", "conosce/sanciones_resumen.parquet")
                stats["rows_updated"] += self._enrich_proveedores_sanciones(session, sanc_df)

            # 4. Load Procedimientos
            if self.storage.exists("silver", f"{prefix}/procedimientos.parquet"):
                proc_df = self.storage.read_parquet("silver", f"{prefix}/procedimientos.parquet")
                ins, upd = self._upsert_procedimientos(session, proc_df)
                stats["rows_inserted"] += ins
                stats["rows_updated"] += upd
                stats["rows_processed"] += len(proc_df)

            session.commit()

            # 5. Load Fact Adjudicaciones
            if self.storage.exists("silver", f"{prefix}/adjudicaciones.parquet"):
                adj_df = self.storage.read_parquet("silver", f"{prefix}/adjudicaciones.parquet")
                ins, upd = self._upsert_adjudicaciones(session, adj_df, run_id)
                stats["rows_inserted"] += ins
                stats["rows_updated"] += upd
                stats["rows_processed"] += len(adj_df)

            # 6. Load Fact Contratos
            if self.storage.exists("silver", f"{prefix}/contratos.parquet"):
                con_df = self.storage.read_parquet("silver", f"{prefix}/contratos.parquet")
                ins, upd = self._upsert_contratos(session, con_df, run_id)
                stats["rows_inserted"] += ins
                stats["rows_updated"] += upd
                stats["rows_processed"] += len(con_df)

            session.commit()

        self.export_gold_marts()
        self.logger.info("Warehouse load completed", extra={"extra_fields": stats})
        return stats

    def _upsert_entidades(self, session: Session, df: pd.DataFrame) -> tuple[int, int]:
        existing = {
            e.entidad_key: e for e in session.scalars(select(DimEntidades)).all()
        }
        inserted = 0
        updated = 0
        for _, row in df.iterrows():
            key = _clean_str(row.get("entidad_key"), 64)
            if not key:
                continue
            nombre = _clean_str(row.get("nombre"), 300) or key
            depto = _clean_str(row.get("departamento"), 100)
            prov = _clean_str(row.get("provincia"), 120)
            dist = _clean_str(row.get("distrito"), 120)
            ruc = _clean_str(row.get("ruc"), 11)
            cod = _clean_str(row.get("codconsucode"), 32)
            siaf = _clean_str(row.get("codigo_siaf"), 32)
            estado = _clean_str(row.get("estado"), 40)
            src = _clean_str(row.get("source_system"), 32) or "ocds"

            if key in existing:
                obj = existing[key]
                changed = False
                # Prefer CONOSCE geographic enrichment when missing
                if depto and (not obj.departamento or src == "conosce"):
                    obj.departamento = depto
                    obj.provincia = prov or obj.provincia
                    obj.distrito = dist or obj.distrito
                    changed = True
                if ruc and not obj.ruc:
                    obj.ruc = ruc
                    changed = True
                if siaf and not obj.codigo_siaf:
                    obj.codigo_siaf = siaf
                    changed = True
                if changed:
                    updated += 1
            else:
                obj = DimEntidades(
                    entidad_key=key,
                    codconsucode=cod,
                    ruc=ruc,
                    nombre=nombre,
                    departamento=depto,
                    provincia=prov,
                    distrito=dist,
                    codigo_siaf=siaf,
                    estado=estado,
                    source_system=src,
                )
                session.add(obj)
                existing[key] = obj
                inserted += 1
        session.flush()
        return inserted, updated

    def _upsert_proveedores(self, session: Session, df: pd.DataFrame) -> tuple[int, int]:
        existing = {
            p.proveedor_key: p for p in session.scalars(select(DimProveedores)).all()
        }
        inserted = 0
        updated = 0
        for _, row in df.iterrows():
            key = _clean_str(row.get("proveedor_key"), 80)
            if not key:
                continue
            razon = _clean_str(row.get("razon_social"), 300) or key
            ruc = _clean_str(row.get("ruc"), 11)
            tipo = _clean_str(row.get("tipo_proveedor"), 64)
            depto = _clean_str(row.get("departamento"), 100)
            prov = _clean_str(row.get("provincia"), 120)
            dist = _clean_str(row.get("distrito"), 120)
            if key in existing:
                obj = existing[key]
                if depto and not obj.departamento:
                    obj.departamento = depto
                    obj.provincia = prov
                    obj.distrito = dist
                    updated += 1
            else:
                obj = DimProveedores(
                    proveedor_key=key,
                    ruc=ruc,
                    razon_social=razon,
                    tipo_proveedor=tipo,
                    departamento=depto,
                    provincia=prov,
                    distrito=dist,
                )
                session.add(obj)
                existing[key] = obj
                inserted += 1
        session.flush()
        return inserted, updated

    def _enrich_proveedores_sanciones(self, session: Session, df: pd.DataFrame) -> int:
        if df.empty:
            return 0
        lookup = {
            str(r["ruc"]): (int(r["cantidad_sanciones"]), int(r["cantidad_penalidades"]))
            for _, r in df.iterrows()
            if pd.notna(r.get("ruc"))
        }
        updated = 0
        for prov in session.scalars(select(DimProveedores).where(DimProveedores.ruc.isnot(None))).all():
            if prov.ruc in lookup:
                sanc, pen = lookup[prov.ruc]
                if prov.cantidad_sanciones != sanc or prov.cantidad_penalidades != pen:
                    prov.cantidad_sanciones = sanc
                    prov.cantidad_penalidades = pen
                    updated += 1
        session.flush()
        return updated

    def _upsert_procedimientos(self, session: Session, df: pd.DataFrame) -> tuple[int, int]:
        existing = {
            p.ocid: p for p in session.scalars(select(DimProcedimientos)).all()
        }
        inserted = 0
        updated = 0
        for _, row in df.iterrows():
            ocid = _clean_str(row.get("ocid"), 100)
            if not ocid:
                continue
            titulo = _clean_str(row.get("titulo"), 500)
            tipo = _clean_str(row.get("tipo_procedimiento"), 180)
            mod = _clean_str(row.get("modalidad"), 80)
            obj_cat = _clean_str(row.get("objeto_contractual"), 80)
            estado = _clean_str(row.get("estado"), 80)
            tender_id = _clean_str(row.get("tender_id"), 64)
            fpub = _to_datetime(row.get("fecha_publicacion"))
            if ocid in existing:
                rec = existing[ocid]
                if estado and rec.estado != estado:
                    rec.estado = estado
                    updated += 1
            else:
                rec = DimProcedimientos(
                    ocid=ocid,
                    tender_id=tender_id,
                    titulo=titulo,
                    tipo_procedimiento=tipo,
                    modalidad=mod,
                    objeto_contractual=obj_cat,
                    estado=estado,
                    fecha_publicacion=fpub,
                )
                session.add(rec)
                existing[ocid] = rec
                inserted += 1
        session.flush()
        return inserted, updated

    def _get_or_create_tiempo(self, session: Session, cache: dict[int, DimTiempo], d: date) -> int:
        tid = int(d.strftime("%Y%m%d"))
        if tid not in cache:
            rec = DimTiempo(
                tiempo_id=tid,
                fecha=d,
                dia=d.day,
                mes=d.month,
                trimestre=(d.month - 1) // 3 + 1,
                anio=d.year,
            )
            session.add(rec)
            session.flush()
            cache[tid] = rec
        return tid

    def _get_or_create_ubicacion(
        self,
        session: Session,
        cache: dict[tuple[str, str, str], int],
        depto: str | None,
        prov: str | None,
        dist: str | None,
    ) -> int:
        d = (depto or "NO ESPECIFICADO").upper()[:100]
        p = (prov or "NO ESPECIFICADO").upper()[:120]
        di = (dist or "NO ESPECIFICADO").upper()[:120]
        key = (d, p, di)
        if key not in cache:
            rec = DimUbicacion(departamento=d, provincia=p, distrito=di)
            session.add(rec)
            session.flush()
            cache[key] = rec.ubicacion_id
        return cache[key]

    def _upsert_adjudicaciones(self, session: Session, df: pd.DataFrame, run_id: str) -> tuple[int, int]:
        proc_map = {p.ocid: p.procedimiento_id for p in session.scalars(select(DimProcedimientos)).all()}
        prov_map = {p.proveedor_key: p.proveedor_id for p in session.scalars(select(DimProveedores)).all()}
        ent_objs = {e.entidad_key: e for e in session.scalars(select(DimEntidades)).all()}
        tiempo_cache = {t.tiempo_id: t for t in session.scalars(select(DimTiempo)).all()}
        ubi_cache = {
            (u.departamento, u.provincia, u.distrito): u.ubicacion_id
            for u in session.scalars(select(DimUbicacion)).all()
        }
        existing_adj = {a.adjudicacion_id: a for a in session.scalars(select(FactAdjudicaciones)).all()}

        inserted = 0
        updated = 0
        for _, row in df.iterrows():
            adj_id = _clean_str(row.get("adjudicacion_id"), 120)
            ocid = _clean_str(row.get("ocid"), 100)
            f_adj = _to_date(row.get("fecha_adjudicacion"))
            if not adj_id or not ocid or not f_adj:
                continue

            # Ensure procedure exists
            proc_id = proc_map.get(ocid)
            if not proc_id:
                new_p = DimProcedimientos(ocid=ocid, objeto_contractual=_clean_str(row.get("objeto_contractual"), 80), estado="Adjudicado")
                session.add(new_p)
                session.flush()
                proc_id = new_p.procedimiento_id
                proc_map[ocid] = proc_id

            prov_key = _clean_str(row.get("proveedor_key"), 80)
            prov_id = prov_map.get(prov_key) if prov_key else None
            if prov_key and not prov_id:
                new_prov = DimProveedores(
                    proveedor_key=prov_key,
                    razon_social=_clean_str(row.get("proveedor_nombre"), 300) or prov_key,
                )
                session.add(new_prov)
                session.flush()
                prov_id = new_prov.proveedor_id
                prov_map[prov_key] = prov_id

            ent_key = _clean_str(row.get("entidad_key"), 64)
            ent_obj = ent_objs.get(ent_key) if ent_key else None
            ent_id = ent_obj.entidad_id if ent_obj else None

            tiempo_id = self._get_or_create_tiempo(session, tiempo_cache, f_adj)
            ubicacion_id = self._get_or_create_ubicacion(
                session,
                ubi_cache,
                ent_obj.departamento if ent_obj else None,
                ent_obj.provincia if ent_obj else None,
                ent_obj.distrito if ent_obj else None,
            )

            monto_adj = float(row["monto_adjudicado"])
            monto_ref = float(row["monto_referencial"]) if pd.notna(row.get("monto_referencial")) else None
            moneda = _clean_str(row.get("moneda"), 10) or "PEN"
            obj_cat = _clean_str(row.get("objeto_contractual"), 80)
            cant_items = int(row["cantidad_items"]) if pd.notna(row.get("cantidad_items")) else 1
            cant_postores = int(row["cantidad_postores"]) if pd.notna(row.get("cantidad_postores")) else None

            if adj_id in existing_adj:
                rec = existing_adj[adj_id]
                if rec.monto_adjudicado != monto_adj or rec.run_id != run_id:
                    rec.monto_adjudicado = monto_adj
                    rec.monto_referencial = monto_ref
                    rec.run_id = run_id
                    updated += 1
            else:
                rec = FactAdjudicaciones(
                    adjudicacion_id=adj_id,
                    procedimiento_id=proc_id,
                    proveedor_id=prov_id,
                    entidad_id=ent_id,
                    tiempo_id=tiempo_id,
                    ubicacion_id=ubicacion_id,
                    ocid=ocid,
                    objeto_contractual=obj_cat,
                    moneda=moneda,
                    monto_referencial=monto_ref,
                    monto_adjudicado=monto_adj,
                    cantidad_items=cant_items,
                    cantidad_postores=cant_postores,
                    fecha_adjudicacion=f_adj,
                    run_id=run_id,
                )
                session.add(rec)
                existing_adj[adj_id] = rec
                inserted += 1
        session.flush()
        return inserted, updated

    def _upsert_contratos(self, session: Session, df: pd.DataFrame, run_id: str) -> tuple[int, int]:
        proc_map = {p.ocid: p.procedimiento_id for p in session.scalars(select(DimProcedimientos)).all()}
        existing_con = {c.contrato_id: c for c in session.scalars(select(FactContratos)).all()}
        inserted = 0
        updated = 0
        for _, row in df.iterrows():
            cid = _clean_str(row.get("contrato_id"), 120)
            ocid = _clean_str(row.get("ocid"), 100)
            if not cid or not ocid or ocid not in proc_map:
                continue
            monto = float(row["monto_contrato"]) if pd.notna(row.get("monto_contrato")) else None
            if cid in existing_con:
                rec = existing_con[cid]
                if monto is not None and rec.monto_contrato != monto:
                    rec.monto_contrato = monto
                    rec.run_id = run_id
                    updated += 1
            else:
                rec = FactContratos(
                    contrato_id=cid,
                    adjudicacion_id=_clean_str(row.get("adjudicacion_id"), 120),
                    procedimiento_id=proc_map[ocid],
                    ocid=ocid,
                    titulo=_clean_str(row.get("titulo"), 500),
                    moneda=_clean_str(row.get("moneda"), 10) or "PEN",
                    monto_contrato=monto,
                    fecha_firma=_to_date(row.get("fecha_firma")),
                    fecha_inicio=_to_date(row.get("fecha_inicio")),
                    fecha_fin=_to_date(row.get("fecha_fin")),
                    duracion_dias=int(row["duracion_dias"]) if pd.notna(row.get("duracion_dias")) else None,
                    run_id=run_id,
                )
                session.add(rec)
                existing_con[cid] = rec
                inserted += 1
        session.flush()
        return inserted, updated

    def export_gold_marts(self) -> list[str]:
        """Generate curated Gold Parquet tables from the Data Warehouse."""
        gold_keys: list[str] = []
        query = """
            SELECT
                f.adjudicacion_id,
                f.ocid,
                f.fecha_adjudicacion,
                t.anio,
                t.mes,
                f.objeto_contractual,
                f.moneda,
                f.monto_referencial,
                f.monto_adjudicado,
                f.cantidad_items,
                f.cantidad_postores,
                e.entidad_key,
                e.nombre AS entidad_nombre,
                p.proveedor_key,
                p.ruc AS proveedor_ruc,
                p.razon_social AS proveedor_nombre,
                u.departamento,
                u.provincia,
                pr.tipo_procedimiento
            FROM fact_adjudicaciones f
            JOIN dim_tiempo t ON f.tiempo_id = t.tiempo_id
            JOIN dim_procedimientos pr ON f.procedimiento_id = pr.procedimiento_id
            LEFT JOIN dim_entidades e ON f.entidad_id = e.entidad_id
            LEFT JOIN dim_proveedores p ON f.proveedor_id = p.proveedor_id
            LEFT JOIN dim_ubicacion u ON f.ubicacion_id = u.ubicacion_id
        """
        df = pd.read_sql(query, self.engine)
        if df.empty:
            return gold_keys

        self.storage.write_parquet("gold", "adjudicaciones_curated.parquet", df)
        gold_keys.append("gold/adjudicaciones_curated.parquet")

        ent_summary = (
            df[df["moneda"] == "PEN"]
            .groupby(["entidad_key", "entidad_nombre", "departamento"], dropna=False)
            .agg(
                cantidad_adjudicaciones=("adjudicacion_id", "count"),
                monto_total_pen=("monto_adjudicado", "sum"),
                proveedores_unicos=("proveedor_key", "nunique"),
            )
            .reset_index()
        )
        self.storage.write_parquet("gold", "resumen_entidades.parquet", ent_summary)
        gold_keys.append("gold/resumen_entidades.parquet")

        prov_summary = (
            df[df["moneda"] == "PEN"]
            .groupby(["proveedor_key", "proveedor_ruc", "proveedor_nombre"], dropna=False)
            .agg(
                cantidad_adjudicaciones=("adjudicacion_id", "count"),
                monto_total_pen=("monto_adjudicado", "sum"),
                entidades_unicas=("entidad_key", "nunique"),
            )
            .reset_index()
        )
        self.storage.write_parquet("gold", "resumen_proveedores.parquet", prov_summary)
        gold_keys.append("gold/resumen_proveedores.parquet")
        return gold_keys
