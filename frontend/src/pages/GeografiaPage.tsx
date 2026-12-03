import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { RotateCcw } from "lucide-react";
import { DeptMetric, PeruMap } from "../components/PeruMap";
import { fetchApi, formatCompactPEN, formatNumber, formatPEN } from "../services/api";

export const GeografiaPage: React.FC = () => {
  const [selectedDepto, setSelectedDepto] = useState<string>("");
  const [metric, setMetric] = useState<"monto" | "cantidad">("monto");

  const { data: nationalData } = useQuery<{ departamentos: DeptMetric[]; provincias: any[] }>({
    queryKey: ["geografia-all"],
    queryFn: () => fetchApi("/geografia"),
  });

  const { data: filteredData, isLoading } = useQuery<{ departamentos: DeptMetric[]; provincias: any[] }>({
    queryKey: ["geografia", selectedDepto],
    queryFn: () => fetchApi("/geografia", { departamento: selectedDepto || undefined }),
  });

  const selectedStats = useMemo(() => {
    if (!nationalData?.departamentos) return null;
    if (!selectedDepto) {
      return nationalData.departamentos.reduce(
        (acc, d) => ({
          departamento: "Todo el Perú",
          monto_total_pen: acc.monto_total_pen + d.monto_total_pen,
          cantidad_adjudicaciones: acc.cantidad_adjudicaciones + d.cantidad_adjudicaciones,
          cantidad_proveedores: acc.cantidad_proveedores + d.cantidad_proveedores,
          cantidad_entidades: acc.cantidad_entidades + d.cantidad_entidades,
        }),
        {
          departamento: "Todo el Perú",
          monto_total_pen: 0,
          cantidad_adjudicaciones: 0,
          cantidad_proveedores: 0,
          cantidad_entidades: 0,
        }
      );
    }
    return nationalData.departamentos.find((d) => d.departamento === selectedDepto) || null;
  }, [nationalData, selectedDepto]);

  if (isLoading && !nationalData) {
    return <div className="text-sm text-slate-500 py-12 text-center">Cargando análisis geográfico...</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Análisis Geográfico</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Haz clic en un departamento del mapa para explorar sus provincias e indicadores.
          </p>
        </div>
        {selectedDepto && (
          <button
            onClick={() => setSelectedDepto("")}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm self-start sm:self-auto"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Ver todo el Perú
          </button>
        )}
      </div>

      {/* Main 55/45 Map + Drilldown Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Mapa Departamental del Perú</h2>
              <p className="text-xs text-slate-500">
                {selectedDepto ? `Seleccionado: ${selectedDepto}` : "Vista nacional (24 departamentos + Callao)"}
              </p>
            </div>
            <div className="inline-flex rounded-lg bg-slate-100 p-1 text-xs">
              <button
                onClick={() => setMetric("monto")}
                className={`px-3 py-1 rounded-md font-medium transition-colors ${
                  metric === "monto" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Monto (PEN)
              </button>
              <button
                onClick={() => setMetric("cantidad")}
                className={`px-3 py-1 rounded-md font-medium transition-colors ${
                  metric === "cantidad" ? "bg-white text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Adjudicaciones
              </button>
            </div>
          </div>

          <PeruMap
            data={nationalData?.departamentos || []}
            selectedDepto={selectedDepto}
            onSelectDepto={setSelectedDepto}
            metric={metric}
          />
        </div>

        <div className="lg:col-span-5 space-y-4">
          {/* Selected Region Summary */}
          {selectedStats && (
            <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm space-y-4">
              <div>
                <span className="text-[11px] font-semibold uppercase tracking-wider text-blue-700">
                  {selectedDepto ? "Departamento seleccionado" : "Consolidado nacional"}
                </span>
                <h3 className="text-lg font-bold text-slate-900 mt-0.5">{selectedStats.departamento}</h3>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="bg-slate-50 rounded-lg p-3">
                  <span className="text-[11px] text-slate-500 block">Monto Adjudicado</span>
                  <span className="text-base font-bold text-slate-900 tabular-nums">
                    {formatCompactPEN(selectedStats.monto_total_pen)}
                  </span>
                </div>
                <div className="bg-slate-50 rounded-lg p-3">
                  <span className="text-[11px] text-slate-500 block">Adjudicaciones</span>
                  <span className="text-base font-bold text-slate-900 tabular-nums">
                    {formatNumber(selectedStats.cantidad_adjudicaciones)}
                  </span>
                </div>
                <div className="bg-slate-50 rounded-lg p-3">
                  <span className="text-[11px] text-slate-500 block">Proveedores</span>
                  <span className="text-base font-bold text-slate-900 tabular-nums">
                    {formatNumber(selectedStats.cantidad_proveedores)}
                  </span>
                </div>
                <div className="bg-slate-50 rounded-lg p-3">
                  <span className="text-[11px] text-slate-500 block">Entidades</span>
                  <span className="text-base font-bold text-slate-900 tabular-nums">
                    {formatNumber(selectedStats.cantidad_entidades)}
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* Top Provinces Table */}
          <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200/80 font-semibold text-sm text-slate-900">
              Top Provincias {selectedDepto ? `en ${selectedDepto}` : "(Nacional)"}
            </div>
            <div className="overflow-x-auto max-h-[380px]">
              <table className="w-full text-sm text-left">
                <thead className="bg-slate-50 text-[11px] uppercase text-slate-500 sticky top-0">
                  <tr>
                    <th className="px-4 py-2.5">Provincia</th>
                    <th className="px-4 py-2.5 text-right">Adjud.</th>
                    <th className="px-4 py-2.5 text-right">Monto (PEN)</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {filteredData?.provincias.map((p, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/80">
                      <td className="px-4 py-2.5">
                        <span className="font-medium text-slate-900">{p.provincia}</span>
                        <span className="block text-[11px] text-slate-400">{p.departamento}</span>
                      </td>
                      <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                        {formatNumber(p.cantidad_adjudicaciones)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-semibold text-slate-900 tabular-nums">
                        {formatPEN(p.monto_total_pen)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {/* Full Departments Ranking Table */}
      <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-200/80 font-semibold text-sm text-slate-900">
          Ranking por Departamento
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Departamento</th>
                <th className="px-5 py-3 text-right">Adjudicaciones</th>
                <th className="px-5 py-3 text-right">Entidades</th>
                <th className="px-5 py-3 text-right">Proveedores</th>
                <th className="px-5 py-3 text-right">Monto Total (PEN)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {nationalData?.departamentos.map((d) => (
                <tr
                  key={d.departamento}
                  onClick={() => setSelectedDepto(d.departamento === selectedDepto ? "" : d.departamento)}
                  className={`cursor-pointer hover:bg-blue-50/50 transition-colors ${
                    selectedDepto === d.departamento ? "bg-blue-50" : ""
                  }`}
                >
                  <td className="px-5 py-3 font-medium text-slate-900">{d.departamento}</td>
                  <td className="px-5 py-3 text-right tabular-nums">{formatNumber(d.cantidad_adjudicaciones)}</td>
                  <td className="px-5 py-3 text-right tabular-nums">{formatNumber(d.cantidad_entidades)}</td>
                  <td className="px-5 py-3 text-right tabular-nums">{formatNumber(d.cantidad_proveedores)}</td>
                  <td className="px-5 py-3 text-right font-semibold text-blue-900 tabular-nums">
                    {formatPEN(d.monto_total_pen)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
