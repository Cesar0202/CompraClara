import React from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import { PolarAngleAxis, RadialBar, RadialBarChart, ResponsiveContainer } from "recharts";
import { fetchApi } from "../services/api";

export const CalidadPage: React.FC = () => {
  const { data, isLoading } = useQuery<{ latest_run_id: string | null; checks: any[] }>({
    queryKey: ["quality-checks"],
    queryFn: () => fetchApi("/observabilidad/quality"),
  });

  const passedCount = data?.checks.filter((c) => c.passed).length || 0;
  const totalCount = data?.checks.length || 0;
  const healthPct = totalCount > 0 ? Math.round((passedCount / totalCount) * 100) : 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Calidad de Datos</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Validaciones automáticas de integridad referencial, nulos, duplicados y cobertura geográfica.
          </p>
        </div>
        {data?.latest_run_id && (
          <div className="text-xs bg-white border border-slate-200/80 px-3 py-2 rounded-lg shadow-sm">
            Última ejecución: <span className="font-mono font-semibold">{data.latest_run_id}</span>
          </div>
        )}
      </div>

      {/* Radial Health Gauge + Summary */}
      {!isLoading && totalCount > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm flex items-center gap-4">
            <div className="w-28 h-28 shrink-0 relative">
              <ResponsiveContainer width="100%" height="100%">
                <RadialBarChart
                  innerRadius="72%"
                  outerRadius="100%"
                  data={[{ name: "Salud", value: healthPct, fill: healthPct === 100 ? "#10B981" : "#F59E0B" }]}
                  startAngle={90}
                  endAngle={-270}
                >
                  <PolarAngleAxis type="number" domain={[0, 100]} angleAxisId={0} tick={false} />
                  <RadialBar background={{ fill: "#E2E8F0" }} dataKey="value" cornerRadius={8} />
                </RadialBarChart>
              </ResponsiveContainer>
              <div className="absolute inset-0 flex items-center justify-center">
                <span className="text-lg font-bold text-slate-900 tabular-nums">{healthPct}%</span>
              </div>
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">Salud del Data Warehouse</p>
              <p className="text-xl font-bold text-slate-900 mt-1 tabular-nums">
                {passedCount} / {totalCount} reglas
              </p>
              <p className="text-xs text-emerald-700 mt-0.5">
                {healthPct === 100 ? "Todas las validaciones aprobadas" : "Requiere revisión"}
              </p>
            </div>
          </div>

          <div className="md:col-span-2 bg-white p-5 rounded-xl border border-slate-200/80 shadow-sm grid grid-cols-2 sm:grid-cols-3 gap-4 items-center">
            {data?.checks.slice(0, 3).map((c) => (
              <div key={c.id} className="bg-slate-50 rounded-lg p-3">
                <p className="text-[11px] font-medium text-slate-500 truncate">{c.check_name}</p>
                <p className="text-lg font-bold text-slate-900 mt-1 tabular-nums">{c.metric_value}</p>
                <p className="text-[11px] text-slate-400">Umbral: {c.threshold}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200/80 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-500 text-[11px] uppercase">
              <tr>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3">Regla de Calidad</th>
                <th className="px-4 py-3 text-right">Valor</th>
                <th className="px-4 py-3">Umbral</th>
                <th className="px-4 py-3">Detalle</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {isLoading ? (
                <tr><td colSpan={6} className="p-6 text-center text-slate-500">Cargando...</td></tr>
              ) : (
                data?.checks.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/80">
                    <td className="px-4 py-3">
                      {c.passed ? (
                        <span className="inline-flex items-center gap-1 text-emerald-700 text-xs font-semibold">
                          <CheckCircle2 className="w-4 h-4" /> PASS
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-red-700 text-xs font-semibold">
                          <XCircle className="w-4 h-4" /> FAIL
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">{c.dataset}</td>
                    <td className="px-4 py-3 font-medium text-slate-900">{c.check_name}</td>
                    <td className="px-4 py-3 text-right font-mono text-xs tabular-nums">{c.metric_value}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">{c.threshold}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{c.details}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
