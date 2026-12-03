import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchApi, formatNumber, formatPEN } from "../services/api";

export const ContratacionesPage: React.FC = () => {
  const [q, setQ] = useState("");
  const [objeto, setObjeto] = useState("");
  const [page, setPage] = useState(1);

  const { data, isLoading } = useQuery<{ total: number; items: any[] }>({
    queryKey: ["contrataciones", q, objeto, page],
    queryFn: () =>
      fetchApi("/contrataciones", {
        q: q || undefined,
        objeto_contractual: objeto || undefined,
        page,
        page_size: 20,
      }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Explorador de Contrataciones</h1>
        <p className="text-sm text-slate-500">Consulta de adjudicaciones con trazabilidad por OCID y comparación referencial vs. adjudicado.</p>
      </div>

      <div className="bg-white p-4 rounded-lg border border-slate-200 flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
          placeholder="Buscar por OCID, título, entidad o proveedor..."
          className="flex-1 border border-slate-300 rounded-md px-3 py-2 text-sm"
        />
        <select
          value={objeto}
          onChange={(e) => {
            setObjeto(e.target.value);
            setPage(1);
          }}
          className="border border-slate-300 rounded-md px-3 py-2 text-sm bg-white"
        >
          <option value="">Todos los objetos</option>
          <option value="Bienes">Bienes</option>
          <option value="Servicios">Servicios</option>
          <option value="Obras">Obras</option>
        </select>
      </div>

      <div className="bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-100 text-slate-600 text-xs uppercase">
              <tr>
                <th className="px-4 py-3">Fecha</th>
                <th className="px-4 py-3">OCID / Procedimiento</th>
                <th className="px-4 py-3">Entidad</th>
                <th className="px-4 py-3">Proveedor</th>
                <th className="px-4 py-3">Objeto</th>
                <th className="px-4 py-3 text-right">Adjudicado (PEN)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {isLoading ? (
                <tr><td colSpan={6} className="p-6 text-center text-slate-500">Cargando...</td></tr>
              ) : (
                data?.items.map((row) => (
                  <tr key={row.adjudicacion_id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 text-xs text-slate-600 whitespace-nowrap">{row.fecha_adjudicacion}</td>
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs text-blue-800">{row.ocid}</div>
                      <div className="text-xs text-slate-600 truncate max-w-xs">{row.titulo || row.tipo_procedimiento}</div>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-800 max-w-xs truncate">{row.entidad_nombre || "N/D"}</td>
                    <td className="px-4 py-3 text-xs text-slate-800 max-w-xs truncate">{row.proveedor_nombre || "N/D"}</td>
                    <td className="px-4 py-3 text-xs">{row.objeto_contractual}</td>
                    <td className="px-4 py-3 text-right font-semibold text-slate-900 whitespace-nowrap">
                      {formatPEN(row.monto_adjudicado)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div className="p-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
          <span>Total: {formatNumber(data?.total)} adjudicaciones</span>
          <div className="flex gap-2">
            <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="px-3 py-1 border rounded disabled:opacity-40">
              Anterior
            </button>
            <span className="py-1">Página {page}</span>
            <button
              disabled={!data || page * 20 >= data.total}
              onClick={() => setPage((p) => p + 1)}
              className="px-3 py-1 border rounded disabled:opacity-40"
            >
              Siguiente
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
