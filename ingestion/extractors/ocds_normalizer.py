"""Normalizes Bronze OCDS CSV ZIPs and CONOSCE reference CSVs into Silver Parquet tables."""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from typing import Any

import pandas as pd

from ingestion.logging_utils import get_logger
from ingestion.storage import DataLakeStorage


CATEGORY_MAP = {
    "goods": "Bienes",
    "services": "Servicios",
    "works": "Obras",
    "consultingServices": "Consultoría",
}


def _extract_ruc(raw_id: Any) -> str | None:
    if pd.isna(raw_id):
        return None
    text = str(raw_id).strip()
    m = re.search(r"PE-RUC-(\d{11})", text)
    if m:
        return m.group(1)
    if re.fullmatch(r"\d{11}", text):
        return text
    return None


def _extract_consucode(raw_id: Any) -> str | None:
    if pd.isna(raw_id):
        return None
    text = str(raw_id).strip()
    m = re.search(r"PE-CONSUCODE-(\d+)", text)
    if m:
        return m.group(1)
    return None


def _classify_supplier_type(ruc: str | None) -> str:
    if not ruc:
        return "No identificado / Extranjero"
    if ruc.startswith("20"):
        return "Persona Jurídica"
    if ruc.startswith("10"):
        return "Persona Natural"
    if ruc.startswith(("15", "16", "17")):
        return "Persona Natural / Especial"
    return "Otro"


def _clean_text(val: Any) -> str | None:
    if pd.isna(val):
        return None
    s = re.sub(r"\s+", " ", str(val)).strip()
    return s if s and s.lower() not in {"nan", "none", "null", "-"} else None


@dataclass
class NormalizationStats:
    source_key: str
    extracted_rows: int
    valid_rows: int
    rejected_rows: int
    duplicates_removed: int
    silver_keys: list[str]


class OCDSNormalizer:
    """Transforms Bronze OCDS ZIPs and CONOSCE CSVs into clean, typed Silver Parquet datasets."""

    def __init__(self, storage: DataLakeStorage, log_level: str = "INFO") -> None:
        self.storage = storage
        self.logger = get_logger(__name__, log_level)

    def normalize_conosce_entities(self, run_id: str) -> dict[str, Any]:
        """Normalize CONOSCE entidades_contratantes.csv into Silver Parquet."""
        bronze_key = "conosce/ref/entidades_contratantes.csv"
        raw = self.storage.read_bytes("bronze", bronze_key)
        try:
            df = pd.read_csv(io.BytesIO(raw), sep="|", dtype=str, encoding="utf-8", on_bad_lines="skip")
        except UnicodeDecodeError:
            df = pd.read_csv(io.BytesIO(raw), sep="|", dtype=str, encoding="latin-1", on_bad_lines="skip")
        extracted = len(df)

        df["ruc"] = df["RUC"].apply(_clean_text)
        df["codconsucode"] = df["CODCONSUCODE"].apply(_clean_text)
        df["nombre"] = df["NOMBRE_DE_ENTIDAD"].apply(_clean_text)
        df["departamento"] = df["DEPARTAMENTO"].apply(_clean_text).str.upper()
        df["provincia"] = df["PROVINCIA"].apply(_clean_text).str.upper()
        df["distrito"] = df["DISTRITO"].apply(_clean_text).str.upper()
        df["codigo_siaf"] = df["CODIGO_SIAF"].apply(_clean_text)
        df["estado"] = df["ESTADO"].apply(_clean_text)

        df["entidad_key"] = df.apply(
            lambda r: f"PE-CONSUCODE-{r['codconsucode']}"
            if r["codconsucode"]
            else (f"PE-RUC-{r['ruc']}" if r["ruc"] else None),
            axis=1,
        )

        valid_mask = df["entidad_key"].notna() & df["nombre"].notna()
        valid_df = df.loc[
            valid_mask,
            ["entidad_key", "codconsucode", "ruc", "nombre", "departamento", "provincia", "distrito", "codigo_siaf", "estado"],
        ].copy()
        before_dedup = len(valid_df)
        valid_df = valid_df.drop_duplicates(subset=["entidad_key"], keep="last")
        dups = before_dedup - len(valid_df)
        valid_df["source_system"] = "conosce"
        valid_df["run_id"] = run_id

        silver_key = "conosce/entidades_contratantes.parquet"
        self.storage.write_parquet("silver", silver_key, valid_df)

        return {
            "source_key": bronze_key,
            "silver_key": silver_key,
            "extracted_rows": extracted,
            "valid_rows": len(valid_df),
            "rejected_rows": extracted - before_dedup,
            "duplicates_removed": dups,
        }

    def normalize_conosce_sanciones_penalidades(self, run_id: str) -> dict[str, Any]:
        """Aggregate CONOSCE sancionados.csv and penalidades.csv by RUC into Silver Parquet."""
        sanc_agg = pd.DataFrame(columns=["ruc", "cantidad_sanciones"])
        pen_agg = pd.DataFrame(columns=["ruc", "cantidad_penalidades"])
        extracted = 0

        if self.storage.exists("bronze", "conosce/ref/sancionados.csv"):
            raw_s = self.storage.read_bytes("bronze", "conosce/ref/sancionados.csv")
            try:
                df_s = pd.read_csv(io.BytesIO(raw_s), sep="|", dtype=str, encoding="utf-8", on_bad_lines="skip")
            except UnicodeDecodeError:
                df_s = pd.read_csv(io.BytesIO(raw_s), sep="|", dtype=str, encoding="latin-1", on_bad_lines="skip")
            extracted += len(df_s)
            if "RUC" in df_s.columns:
                df_s["ruc"] = df_s["RUC"].apply(_clean_text)
                sanc_agg = (
                    df_s[df_s["ruc"].notna()]
                    .groupby("ruc", as_index=False)
                    .size()
                    .rename(columns={"size": "cantidad_sanciones"})
                )

        if self.storage.exists("bronze", "conosce/ref/penalidades.csv"):
            raw_p = self.storage.read_bytes("bronze", "conosce/ref/penalidades.csv")
            try:
                df_p = pd.read_csv(io.BytesIO(raw_p), sep="|", dtype=str, encoding="utf-8", on_bad_lines="skip")
            except UnicodeDecodeError:
                df_p = pd.read_csv(io.BytesIO(raw_p), sep="|", dtype=str, encoding="latin-1", on_bad_lines="skip")
            extracted += len(df_p)
            ruc_col = "RUC CONTRATISTA" if "RUC CONTRATISTA" in df_p.columns else None
            if ruc_col:
                df_p["ruc"] = df_p[ruc_col].apply(_clean_text)
                pen_agg = (
                    df_p[df_p["ruc"].notna()]
                    .groupby("ruc", as_index=False)
                    .size()
                    .rename(columns={"size": "cantidad_penalidades"})
                )

        merged = pd.merge(sanc_agg, pen_agg, on="ruc", how="outer").fillna(0)
        merged["cantidad_sanciones"] = merged["cantidad_sanciones"].astype(int)
        merged["cantidad_penalidades"] = merged["cantidad_penalidades"].astype(int)
        merged["run_id"] = run_id

        silver_key = "conosce/sanciones_resumen.parquet"
        self.storage.write_parquet("silver", silver_key, merged)
        return {
            "silver_key": silver_key,
            "extracted_rows": extracted,
            "rucs_resumen": len(merged),
        }

    def normalize_ocds_month(
        self,
        source: str,
        year: int,
        month: int,
        run_id: str,
    ) -> NormalizationStats:
        """Normalize one monthly OCDS CSV ZIP from Bronze into Silver Parquet tables."""
        bronze_key = f"ocds/{source}/{year}/{month:02d}/ocds_{source}_{year}_{month:02d}.zip"
        raw_zip = self.storage.read_bytes("bronze", bronze_key)

        with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
            names = set(zf.namelist())

            def _read_csv(fname: str) -> pd.DataFrame:
                if fname not in names:
                    return pd.DataFrame()
                with zf.open(fname) as f:
                    return pd.read_csv(f, dtype=str, low_memory=False)

            records_df = _read_csv("records.csv")
            parties_df = _read_csv("com_parties.csv")
            add_ids_df = _read_csv("com_par_additionalIdentifiers.csv")
            awards_df = _read_csv("com_awards.csv")
            suppliers_df = _read_csv("com_awa_suppliers.csv")
            items_df = _read_csv("com_awa_items.csv")
            contracts_df = _read_csv("com_contracts.csv")

        total_extracted = len(records_df) + len(awards_df) + len(contracts_df)
        total_rejected = 0
        total_dups = 0
        silver_keys: list[str] = []

        # 1. Procedimientos
        proc_df = self._build_procedimientos(records_df, awards_df, run_id)
        if not proc_df.empty:
            before = len(proc_df)
            proc_df = proc_df.drop_duplicates(subset=["ocid"], keep="last")
            total_dups += before - len(proc_df)
            k = f"ocds/{source}/{year}/{month:02d}/procedimientos.parquet"
            self.storage.write_parquet("silver", k, proc_df)
            silver_keys.append(k)

        # 2. Entidades (from OCDS parties with buyer role)
        ent_df = self._build_ocds_entidades(records_df, parties_df, add_ids_df, run_id)
        if not ent_df.empty:
            ent_df = ent_df.drop_duplicates(subset=["entidad_key"], keep="last")
            k = f"ocds/{source}/{year}/{month:02d}/entidades.parquet"
            self.storage.write_parquet("silver", k, ent_df)
            silver_keys.append(k)

        # 3. Proveedores
        prov_df = self._build_proveedores(suppliers_df, parties_df, add_ids_df, run_id)
        if not prov_df.empty:
            prov_df = prov_df.drop_duplicates(subset=["proveedor_key"], keep="last")
            k = f"ocds/{source}/{year}/{month:02d}/proveedores.parquet"
            self.storage.write_parquet("silver", k, prov_df)
            silver_keys.append(k)

        # 4. Adjudicaciones (with quarantine for invalid rows)
        adj_valid, adj_invalid, adj_dups = self._build_adjudicaciones(
            awards_df, suppliers_df, records_df, items_df, run_id
        )
        total_dups += adj_dups
        total_rejected += len(adj_invalid)
        if not adj_valid.empty:
            k = f"ocds/{source}/{year}/{month:02d}/adjudicaciones.parquet"
            self.storage.write_parquet("silver", k, adj_valid)
            silver_keys.append(k)
        if not adj_invalid.empty:
            qk = f"quarantine/ocds/{source}/{year}/{month:02d}/adjudicaciones_invalid.parquet"
            self.storage.write_parquet("silver", qk, adj_invalid)

        # 5. Contratos
        con_df, con_dups = self._build_contratos(contracts_df, run_id)
        total_dups += con_dups
        if not con_df.empty:
            k = f"ocds/{source}/{year}/{month:02d}/contratos.parquet"
            self.storage.write_parquet("silver", k, con_df)
            silver_keys.append(k)

        valid_total = len(proc_df) + len(adj_valid) + len(con_df)
        self.logger.info(
            "Completed Silver normalization for OCDS month",
            extra={
                "extra_fields": {
                    "source": source,
                    "year": year,
                    "month": month,
                    "extracted_rows": total_extracted,
                    "valid_rows": valid_total,
                    "rejected_rows": total_rejected,
                    "duplicates_removed": total_dups,
                }
            },
        )
        return NormalizationStats(
            source_key=bronze_key,
            extracted_rows=total_extracted,
            valid_rows=valid_total,
            rejected_rows=total_rejected,
            duplicates_removed=total_dups,
            silver_keys=silver_keys,
        )

    def _build_procedimientos(
        self, records_df: pd.DataFrame, awards_df: pd.DataFrame, run_id: str
    ) -> pd.DataFrame:
        if records_df.empty:
            return pd.DataFrame()
        awarded_ocids = set(awards_df["ocid"].dropna()) if not awards_df.empty else set()
        df = pd.DataFrame()
        df["ocid"] = records_df.get("ocid").apply(_clean_text)
        df["tender_id"] = records_df.get("compiledRelease/tender/id", pd.Series(dtype=str)).apply(_clean_text)
        df["titulo"] = records_df.get("compiledRelease/tender/title", pd.Series(dtype=str)).apply(_clean_text)
        df["descripcion"] = records_df.get("compiledRelease/tender/description", pd.Series(dtype=str)).apply(_clean_text)
        df["entidad_key"] = records_df.get("compiledRelease/buyer/id", pd.Series(dtype=str)).apply(_clean_text)
        df["entidad_nombre"] = records_df.get("compiledRelease/buyer/name", pd.Series(dtype=str)).apply(_clean_text)
        raw_date = records_df.get(
            "compiledRelease/tender/datePublished",
            records_df.get("compiledRelease/date", pd.Series(dtype=str)),
        )
        df["fecha_publicacion"] = pd.to_datetime(raw_date, errors="coerce", utc=True).dt.tz_localize(None)
        df["tipo_procedimiento"] = records_df.get(
            "compiledRelease/tender/procurementMethodDetails", pd.Series(dtype=str)
        ).apply(_clean_text)
        df["modalidad"] = records_df.get(
            "compiledRelease/tender/procurementMethod", pd.Series(dtype=str)
        ).apply(_clean_text)
        raw_cat = records_df.get(
            "compiledRelease/tender/mainProcurementCategory", pd.Series(dtype=str)
        ).apply(_clean_text)
        df["objeto_contractual"] = raw_cat.map(lambda c: CATEGORY_MAP.get(c, c or "No especificado"))
        amt_pen = pd.to_numeric(records_df.get("compiledRelease/tender/value/amount_PEN"), errors="coerce")
        amt_raw = pd.to_numeric(records_df.get("compiledRelease/tender/value/amount"), errors="coerce")
        df["moneda"] = records_df.get("compiledRelease/tender/value/currency", pd.Series(dtype=str)).apply(_clean_text).fillna("PEN")
        df["monto_referencial"] = amt_pen.fillna(amt_raw)
        df["cantidad_postores"] = pd.to_numeric(
            records_df.get("compiledRelease/tender/numberOfTenderers"), errors="coerce"
        ).astype("Int64")
        df["estado"] = df["ocid"].map(lambda o: "Adjudicado" if o in awarded_ocids else "Convocado / En proceso")
        df["run_id"] = run_id
        return df[df["ocid"].notna()].copy()

    def _build_ocds_entidades(
        self,
        records_df: pd.DataFrame,
        parties_df: pd.DataFrame,
        add_ids_df: pd.DataFrame,
        run_id: str,
    ) -> pd.DataFrame:
        if parties_df.empty and records_df.empty:
            return pd.DataFrame()

        ruc_map: dict[str, str] = {}
        if not add_ids_df.empty:
            ruc_rows = add_ids_df[
                add_ids_df.get("compiledRelease/parties/0/additionalIdentifiers/0/scheme", pd.Series(dtype=str)) == "PE-RUC"
            ]
            for _, r in ruc_rows.iterrows():
                pid = _clean_text(r.get("compiledRelease/parties/0/id"))
                rid = _clean_text(r.get("compiledRelease/parties/0/additionalIdentifiers/0/id"))
                if pid and rid:
                    ruc_map[pid] = rid

        buyers = parties_df[
            parties_df.get("compiledRelease/parties/0/roles", pd.Series(dtype=str)).fillna("").str.contains("buyer", case=False)
        ].copy()
        if buyers.empty:
            return pd.DataFrame()

        df = pd.DataFrame()
        df["entidad_key"] = buyers["compiledRelease/parties/0/id"].apply(_clean_text)
        df["codconsucode"] = df["entidad_key"].apply(_extract_consucode)
        df["ruc"] = df["entidad_key"].map(lambda k: ruc_map.get(k) or _extract_ruc(k))
        df["nombre"] = buyers["compiledRelease/parties/0/name"].apply(_clean_text)
        df["departamento"] = buyers.get("compiledRelease/parties/0/address/department", pd.Series(dtype=str)).apply(_clean_text)
        df["provincia"] = buyers.get("compiledRelease/parties/0/address/region", pd.Series(dtype=str)).apply(_clean_text)
        df["distrito"] = buyers.get("compiledRelease/parties/0/address/locality", pd.Series(dtype=str)).apply(_clean_text)
        df["departamento"] = df["departamento"].str.upper()
        df["provincia"] = df["provincia"].str.upper()
        df["distrito"] = df["distrito"].str.upper()
        df["source_system"] = "ocds"
        df["run_id"] = run_id
        return df[df["entidad_key"].notna() & df["nombre"].notna()].copy()

    def _build_proveedores(
        self,
        suppliers_df: pd.DataFrame,
        parties_df: pd.DataFrame,
        add_ids_df: pd.DataFrame,
        run_id: str,
    ) -> pd.DataFrame:
        if suppliers_df.empty:
            return pd.DataFrame()

        party_addr: dict[str, tuple[str | None, str | None, str | None]] = {}
        if not parties_df.empty:
            for _, r in parties_df.iterrows():
                pid = _clean_text(r.get("compiledRelease/parties/0/id"))
                if pid and pid not in party_addr:
                    party_addr[pid] = (
                        _clean_text(r.get("compiledRelease/parties/0/address/department")),
                        _clean_text(r.get("compiledRelease/parties/0/address/region")),
                        _clean_text(r.get("compiledRelease/parties/0/address/locality")),
                    )

        df = pd.DataFrame()
        df["proveedor_key"] = suppliers_df.get("compiledRelease/awards/0/suppliers/0/id", pd.Series(dtype=str)).apply(_clean_text)
        df["razon_social"] = suppliers_df.get("compiledRelease/awards/0/suppliers/0/name", pd.Series(dtype=str)).apply(_clean_text)
        df = df[df["proveedor_key"].notna()].copy()
        df["ruc"] = df["proveedor_key"].apply(_extract_ruc)
        df["tipo_proveedor"] = df["ruc"].apply(_classify_supplier_type)
        df["departamento"] = df["proveedor_key"].map(lambda k: (party_addr.get(k, (None, None, None))[0] or "").upper() or None)
        df["provincia"] = df["proveedor_key"].map(lambda k: (party_addr.get(k, (None, None, None))[1] or "").upper() or None)
        df["distrito"] = df["proveedor_key"].map(lambda k: (party_addr.get(k, (None, None, None))[2] or "").upper() or None)
        df["run_id"] = run_id
        return df

    def _build_adjudicaciones(
        self,
        awards_df: pd.DataFrame,
        suppliers_df: pd.DataFrame,
        records_df: pd.DataFrame,
        items_df: pd.DataFrame,
        run_id: str,
    ) -> tuple[pd.DataFrame, pd.DataFrame, int]:
        if awards_df.empty:
            return pd.DataFrame(), pd.DataFrame(), 0

        df = pd.DataFrame()
        df["adjudicacion_id"] = awards_df.get("compiledRelease/awards/0/id", pd.Series(dtype=str)).apply(_clean_text)
        df["ocid"] = awards_df.get("ocid", pd.Series(dtype=str)).apply(_clean_text)
        df["monto_adjudicado"] = pd.to_numeric(awards_df.get("compiledRelease/awards/0/value/amount"), errors="coerce")
        df["moneda"] = awards_df.get("compiledRelease/awards/0/value/currency", pd.Series(dtype=str)).apply(_clean_text).fillna("PEN")
        df["fecha_adjudicacion"] = pd.to_datetime(
            awards_df.get("compiledRelease/awards/0/date"), errors="coerce", utc=True
        ).dt.tz_localize(None)

        # Join supplier (1st supplier per award for primary grain; consortiums kept via supplier_key)
        if not suppliers_df.empty:
            sup_dedup = suppliers_df.drop_duplicates(subset=["ocid", "compiledRelease/awards/0/id"]).copy()
            sup_dedup = sup_dedup.rename(
                columns={
                    "compiledRelease/awards/0/id": "adjudicacion_id",
                    "compiledRelease/awards/0/suppliers/0/id": "proveedor_key",
                    "compiledRelease/awards/0/suppliers/0/name": "proveedor_nombre",
                }
            )
            df = df.merge(
                sup_dedup[["ocid", "adjudicacion_id", "proveedor_key", "proveedor_nombre"]],
                on=["ocid", "adjudicacion_id"],
                how="left",
            )
        else:
            df["proveedor_key"] = None
            df["proveedor_nombre"] = None

        # Join procedure context
        if not records_df.empty:
            rec_ctx = records_df[
                [
                    c
                    for c in [
                        "ocid",
                        "compiledRelease/tender/id",
                        "compiledRelease/buyer/id",
                        "compiledRelease/tender/mainProcurementCategory",
                        "compiledRelease/tender/value/amount_PEN",
                        "compiledRelease/tender/value/amount",
                        "compiledRelease/tender/numberOfTenderers",
                    ]
                    if c in records_df.columns
                ]
            ].drop_duplicates(subset=["ocid"])
            rec_ctx = rec_ctx.rename(
                columns={
                    "compiledRelease/tender/id": "tender_id",
                    "compiledRelease/buyer/id": "entidad_key",
                    "compiledRelease/tender/mainProcurementCategory": "raw_category",
                    "compiledRelease/tender/numberOfTenderers": "cantidad_postores",
                }
            )
            rec_ctx["monto_referencial"] = pd.to_numeric(
                rec_ctx.get("compiledRelease/tender/value/amount_PEN"), errors="coerce"
            ).fillna(pd.to_numeric(rec_ctx.get("compiledRelease/tender/value/amount"), errors="coerce"))
            rec_ctx["objeto_contractual"] = rec_ctx.get("raw_category", pd.Series(dtype=str)).apply(
                lambda c: CATEGORY_MAP.get(_clean_text(c) or "", _clean_text(c) or "No especificado")
            )
            rec_ctx["cantidad_postores"] = pd.to_numeric(rec_ctx.get("cantidad_postores"), errors="coerce").astype("Int64")
            df = df.merge(
                rec_ctx[["ocid", "tender_id", "entidad_key", "objeto_contractual", "monto_referencial", "cantidad_postores"]],
                on="ocid",
                how="left",
            )

        # Item counts per award
        if not items_df.empty:
            item_counts = (
                items_df.groupby(["ocid", "compiledRelease/awards/0/id"], dropna=False)
                .size()
                .reset_index(name="cantidad_items")
                .rename(columns={"compiledRelease/awards/0/id": "adjudicacion_id"})
            )
            df = df.merge(item_counts, on=["ocid", "adjudicacion_id"], how="left")
            df["cantidad_items"] = df["cantidad_items"].fillna(1).astype("Int64")
        else:
            df["cantidad_items"] = 1

        df["run_id"] = run_id

        # Quality split: valid vs quarantine
        reasons = []
        for _, row in df.iterrows():
            r_list = []
            if pd.isna(row.get("adjudicacion_id")):
                r_list.append("missing_adjudicacion_id")
            if pd.isna(row.get("ocid")):
                r_list.append("missing_ocid")
            if pd.isna(row.get("monto_adjudicado")) or float(row["monto_adjudicado"]) < 0:
                r_list.append("invalid_or_negative_monto")
            if pd.isna(row.get("fecha_adjudicacion")):
                r_list.append("invalid_fecha_adjudicacion")
            reasons.append(",".join(r_list) if r_list else None)

        df["_rejection_reason"] = reasons
        invalid_df = df[df["_rejection_reason"].notna()].copy()
        valid_df = df[df["_rejection_reason"].isna()].drop(columns=["_rejection_reason"]).copy()

        before_dedup = len(valid_df)
        valid_df = valid_df.drop_duplicates(subset=["adjudicacion_id"], keep="last")
        dups = before_dedup - len(valid_df)
        return valid_df, invalid_df, dups

    def _build_contratos(self, contracts_df: pd.DataFrame, run_id: str) -> tuple[pd.DataFrame, int]:
        if contracts_df.empty:
            return pd.DataFrame(), 0
        df = pd.DataFrame()
        df["contrato_id"] = contracts_df.get("compiledRelease/contracts/0/id", pd.Series(dtype=str)).apply(_clean_text)
        df["adjudicacion_id"] = contracts_df.get("compiledRelease/contracts/0/awardID", pd.Series(dtype=str)).apply(_clean_text)
        df["ocid"] = contracts_df.get("ocid", pd.Series(dtype=str)).apply(_clean_text)
        df["titulo"] = contracts_df.get("compiledRelease/contracts/0/title", pd.Series(dtype=str)).apply(_clean_text)
        df["fecha_inicio"] = pd.to_datetime(
            contracts_df.get("compiledRelease/contracts/0/period/startDate"), errors="coerce", utc=True
        ).dt.tz_localize(None)
        df["fecha_fin"] = pd.to_datetime(
            contracts_df.get("compiledRelease/contracts/0/period/endDate"), errors="coerce", utc=True
        ).dt.tz_localize(None)
        df["duracion_dias"] = pd.to_numeric(
            contracts_df.get("compiledRelease/contracts/0/period/durationInDays"), errors="coerce"
        ).astype("Int64")
        df["monto_contrato"] = pd.to_numeric(contracts_df.get("compiledRelease/contracts/0/value/amount"), errors="coerce")
        df["moneda"] = contracts_df.get("compiledRelease/contracts/0/value/currency", pd.Series(dtype=str)).apply(_clean_text).fillna("PEN")
        df["fecha_firma"] = pd.to_datetime(
            contracts_df.get("compiledRelease/contracts/0/dateSigned"), errors="coerce", utc=True
        ).dt.tz_localize(None)
        df["run_id"] = run_id

        df = df[df["contrato_id"].notna() & df["ocid"].notna()].copy()
        before = len(df)
        df = df.drop_duplicates(subset=["contrato_id"], keep="last")
        return df, before - len(df)
