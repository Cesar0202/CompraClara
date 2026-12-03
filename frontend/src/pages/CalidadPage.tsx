import React from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import { fetchApi } from "../services/api";

export const CalidadPage: React.FC = () => {
  const { data, isLoading } = useQuery<{ latest_run_id: string | null; checks: any[] }>({
    queryKey: ["quality-checks"],
    queryFn: () => fetchApi("/observabilidad/quality"),
  });

  const passedCount = data?.checks.filter((c) => c.passed).length || 0;
  const totalCount = data?.checks.length || 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Calidad de Datos</h1>
          <p className="text-sm text-slate-500">
            Validaciones automáticas de integridad referencial, nulos, duplicados y cobertura geográfica.
          </p>
        </div>
        {data?.latest_run_id && (
          <div className="text-xs bg-white border border-slate-200 px-3 py-2 rounded-md">
            Última ejecución: <span className="font-mono font-semibold">{data.latest_run_id}</span> ·{" "}
            <span className="text-emerald-700 font-semibold">{passedCount}/{totalCount} aprobadas</span>
          </div>
        )}
      </div>

      <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-100 text-slate-600 text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3">Dataset</th>
                <th className="px-4 py-3">Regla de Calidad</th>
                <th className="px-4 py-3 text-right">Valor</th>
                <th className="px-4 py-3">Umbral</th>
                <th className="px-4 py-3">Detalle</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {isLoading ? (
                <tr><td colSpan={6} className="p-6 text-center text-slate-500">Cargando...</td></tr>
              ) : (
                data?.checks.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50">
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
                    <td className="px-4 py-3 text-right font-mono text-xs">{c.metric_value}</td>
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
