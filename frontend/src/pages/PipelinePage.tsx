import React from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchApi, formatNumber } from "../services/api";

export const PipelinePage: React.FC = () => {
  const { data, isLoading } = useQuery<{ runs: any[] }>({
    queryKey: ["pipeline-runs"],
    queryFn: () => fetchApi("/observabilidad/runs"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Observabilidad del Data Pipeline</h1>
        <p className="text-sm text-slate-500">
          Historial de ejecuciones ETL/ELT (Bronze → Silver → Data Warehouse → Gold), duración y conteo de filas.
        </p>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-100 text-slate-600 text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Run ID</th>
                <th className="px-4 py-3">Fuente</th>
                <th className="px-4 py-3">Estado</th>
                <th className="px-4 py-3 text-right">Duración</th>
                <th className="px-4 py-3 text-right">Extraídas</th>
                <th className="px-4 py-3 text-right">Insertadas</th>
                <th className="px-4 py-3 text-right">Rechazadas</th>
                <th className="px-4 py-3 text-right">Duplicados</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {isLoading ? (
                <tr><td colSpan={8} className="p-6 text-center text-slate-500">Cargando...</td></tr>
              ) : (
                data?.runs.map((r) => (
                  <tr key={r.run_id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs text-slate-800">{r.run_id}</td>
                    <td className="px-4 py-3 text-xs">{r.source_name}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`px-2 py-0.5 rounded text-xs font-semibold uppercase ${
                          r.status === "success"
                            ? "bg-emerald-100 text-emerald-800"
                            : r.status === "failed"
                            ? "bg-red-100 text-red-800"
                            : "bg-blue-100 text-blue-800"
                        }`}
                      >
                        {r.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-xs">{r.duration_seconds ? `${r.duration_seconds}s` : "-"}</td>
                    <td className="px-4 py-3 text-right">{formatNumber(r.rows_extracted)}</td>
                    <td className="px-4 py-3 text-right font-medium text-emerald-700">{formatNumber(r.rows_inserted)}</td>
                    <td className="px-4 py-3 text-right text-amber-700">{formatNumber(r.rows_rejected)}</td>
                    <td className="px-4 py-3 text-right">{formatNumber(r.duplicates_detected)}</td>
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
