import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import {
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import { fetchApi, formatCompactPEN, formatNumber } from "../services/api";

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

  const { altaPoints, mediaPoints } = useMemo(() => {
    const items = (data?.items || []).filter((i: any) => i.valor_observado > 0);
    return {
      altaPoints: items.filter((i: any) => i.severidad === "alta"),
      mediaPoints: items.filter((i: any) => i.severidad !== "alta"),
    };
  }, [data]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Detección de Anomalías Estadísticas</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Análisis exploratorio mediante IQR, Z-score robusto (MAD), participación porcentual e índice HHI.
        </p>
      </div>

      {/* Mandatory non-accusatory disclaimer */}
      <div className="bg-amber-50 border border-amber-300/80 rounded-xl p-4 flex items-start gap-3 text-sm text-amber-900">
        <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Aviso metodológico: </span>
          {data?.disclaimer ||
            "Las alertas mostradas son señales estadísticas exploratorias basadas en grupos homogéneos comparables. No constituyen prueba de corrupción, fraude o ilegalidad."}
        </div>
      </div>

      {/* Scatter Plot of Anomalies */}
      {(altaPoints.length > 0 || mediaPoints.length > 0) && (
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Dispersión de Señales Estadísticas (Página actual)</h2>
              <p className="text-xs text-slate-500">Score de anomalía vs. Valor observado (escala logarítmica)</p>
            </div>
            <div className="flex items-center gap-4 text-xs">
              <span className="inline-flex items-center gap-1.5 text-slate-600">
                <span className="w-2.5 h-2.5 rounded-full bg-red-600" /> Severidad Alta
              </span>
              <span className="inline-flex items-center gap-1.5 text-slate-600">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500" /> Severidad Media
              </span>
            </div>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 10 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis
                  type="number"
                  dataKey="score_anomalia"
                  name="Score"
                  tick={{ fontSize: 11, fill: "#64748B" }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  type="number"
                  dataKey="valor_observado"
                  name="Observado"
                  scale="log"
                  domain={["auto", "auto"]}
                  tickFormatter={(v) => (v >= 1000 ? formatCompactPEN(v) : String(v))}
                  tick={{ fontSize: 11, fill: "#64748B" }}
                  axisLine={false}
                  tickLine={false}
                  width={76}
                />
                <ZAxis range={[60, 140]} />
                <Tooltip
                  cursor={{ strokeDasharray: "3 3" }}
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null;
                    const p = payload[0].payload;
                    return (
                      <div className="bg-slate-900 text-white rounded-lg px-3 py-2 text-xs shadow-lg max-w-xs">
                        <p className="font-semibold truncate">{p.registro_nombre || p.registro_id}</p>
                        <p className="text-slate-300 mt-1">{p.indicador}</p>
                        <p className="mt-1 tabular-nums">
                          Score: <strong>{p.score_anomalia}</strong> · Observado: <strong>{formatNumber(p.valor_observado)}</strong>
                        </p>
                      </div>
                    );
                  }}
                />
                <Scatter name="Severidad Alta" data={altaPoints} fill="#DC2626" fillOpacity={0.8} />
                <Scatter name="Severidad Media" data={mediaPoints} fill="#D97706" fillOpacity={0.8} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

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
