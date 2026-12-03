import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { fetchApi, formatNumber } from "../services/api";

export const AnomaliasPage: React.FC = () => {
  const [severidad, setSeveridad] = useState("");
  const [indicador, setIndicador] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery<any>({
    queryKey: ["anomalias", severidad, indicador, page],
    queryFn: () =>
      fetchApi("/anomalias", {
        severidad: severidad || undefined,
        indicador: indicador || undefined,
        page,
        page_size: 15,
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Detección de Anomalías Estadísticas</h1>
        <p className="text-sm text-slate-500">
          Análisis exploratorio mediante IQR, Z-score robusto (MAD), participación porcentual e índice HHI.
        </p>
      </div>

      {/* Mandatory non-accusatory disclaimer */}
      <div className="bg-amber-50 border border-amber-300 rounded-lg p-4 flex items-start gap-3 text-sm text-amber-900">
        <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Aviso metodológico: </span>
          {data?.disclaimer ||
            "Las alertas mostradas son señales estadísticas exploratorias basadas en grupos homogéneos comparables. No constituyen prueba de corrupción, fraude o ilegalidad."}
        </div>
      </div>

      <div className="bg-white p-4 rounded-lg border border-slate-200 flex flex-col sm:flex-row gap-3">
        <select
          value={severidad}
          onChange={(e) => {
            setSeveridad(e.target.value);
            setPage(1);
          }}
          className="border border-slate-300 rounded-md px-3 py-2 text-sm bg-white"
        >
          <option value="">Todas las severidades</option>
          <option value="alta">Severidad Alta</option>
          <option value="media">Severidad Media</option>
        </select>
        <select
          value={indicador}
          onChange={(e) => {
            setIndicador(e.target.value);
            setPage(1);
          }}
          className="flex-1 border border-slate-300 rounded-md px-3 py-2 text-sm bg-white"
        >
          <option value="">Todos los indicadores</option>
          {data?.resumen_indicador?.map((ind: any) => (
            <option key={ind.indicador} value={ind.indicador}>
              {ind.indicador} ({ind.cantidad})
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-3">
        {isLoading ? (
          <div className="text-sm text-slate-500 py-8 text-center">Cargando señales estadísticas...</div>
        ) : (
          data?.items?.map((item: any) => (
            <div key={item.id} className="bg-white rounded-lg border border-slate-200 p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-0.5 text-xs font-semibold rounded uppercase ${
                      item.severidad === "alta"
                        ? "bg-red-100 text-red-800"
                        : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {item.severidad}
                  </span>
                  <span className="text-sm font-semibold text-slate-900">{item.indicador}</span>
                </div>
                <span className="text-xs text-slate-500">Score: {item.score_anomalia} · Método: {item.metodo}</span>
              </div>
              <p className="mt-2 text-sm font-medium text-blue-900">{item.registro_nombre || item.registro_id}</p>
              <p className="mt-1 text-xs text-slate-500">Grupo comparable: {item.grupo_comparacion}</p>
              <p className="mt-2 text-sm text-slate-700">{item.explicacion}</p>
              <div className="mt-3 flex flex-wrap gap-6 text-xs text-slate-600 border-t border-slate-100 pt-2">
                <span>Observado: <strong>{formatNumber(item.valor_observado)}</strong></span>
                <span>Referencia estadística: <strong>{formatNumber(item.referencia_estadistica)}</strong></span>
                <span>Análisis: {String(item.fecha_analisis).slice(0, 19).replace("T", " ")}</span>
              </div>
            </div>
          ))
        )}
      </div>

      <div className="flex items-center justify-between text-xs text-slate-600 bg-white p-3 rounded-lg border border-slate-200">
        <span>Total: {formatNumber(data?.total)} señales estadísticas</span>
        <div className="flex gap-2">
          <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="px-3 py-1 border rounded disabled:opacity-40">
            Anterior
          </button>
          <span className="py-1">Página {page}</span>
          <button
            disabled={!data || page * 15 >= data.total}
            onClick={() => setPage((p) => p + 1)}
            className="px-3 py-1 border rounded disabled:opacity-40"
          >
            Siguiente
          </button>
        </div>
      </div>
    </div>
  );
};
