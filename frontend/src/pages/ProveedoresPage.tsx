import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { fetchApi, formatNumber, formatPEN } from "../services/api";

interface ProveedorRow {
  proveedor_key: string;
  ruc: string | null;
  razon_social: string;
  tipo_proveedor: string;
  departamento: string | null;
  cantidad_adjudicaciones: number;
  monto_total_pen: number;
  entidades_distintas: number;
}

export const ProveedoresPage: React.FC = () => {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [selectedKey, setSelectedKey] = useState<string | null>(null);

  const { data, isLoading } = useQuery<{ total: number; items: ProveedorRow[] }>({
    queryKey: ["proveedores", q, page],
    queryFn: () => fetchApi("/proveedores", { q: q || undefined, page, page_size: 15 }),
  });

  const { data: detail } = useQuery<any>({
    queryKey: ["proveedor-detail", selectedKey],
    queryFn: () => fetchApi(`/proveedores/${encodeURIComponent(selectedKey!)}`),
    enabled: !!selectedKey,
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Explorador de Proveedores</h1>
        <p className="text-sm text-slate-500">
          Ranking por monto adjudicado. El volumen de adjudicaciones es un indicador descriptivo, no prueba de irregularidad.
        </p>
      </div>

      <div className="bg-white p-4 rounded-lg border border-slate-200 flex gap-3">
        <input
          type="text"
          value={q}
          onChange={(e) => {
            setQ(e.target.value);
            setPage(1);
          }}
          placeholder="Buscar por razón social o RUC..."
          className="flex-1 border border-slate-300 rounded-md px-3 py-2 text-sm"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-lg border border-slate-200 shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-100 text-slate-600 text-xs uppercase">
                <tr>
                  <th className="px-4 py-3">Razón Social</th>
                  <th className="px-4 py-3">RUC</th>
                  <th className="px-4 py-3 text-right">Adjudicaciones</th>
                  <th className="px-4 py-3 text-right">Monto Total (PEN)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {isLoading ? (
                  <tr><td colSpan={4} className="p-6 text-center text-slate-500">Cargando...</td></tr>
                ) : (
                  data?.items.map((p) => (
                    <tr
                      key={p.proveedor_key}
                      onClick={() => setSelectedKey(p.proveedor_key)}
                      className={`cursor-pointer hover:bg-blue-50/60 ${selectedKey === p.proveedor_key ? "bg-blue-50" : ""}`}
                    >
                      <td className="px-4 py-3 font-medium text-slate-900">{p.razon_social}</td>
                      <td className="px-4 py-3 text-slate-600 font-mono text-xs">{p.ruc || "N/D"}</td>
                      <td className="px-4 py-3 text-right">{formatNumber(p.cantidad_adjudicaciones)}</td>
                      <td className="px-4 py-3 text-right font-semibold text-blue-900">{formatPEN(p.monto_total_pen)}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
          <div className="p-3 border-t border-slate-200 flex items-center justify-between text-xs text-slate-600">
            <span>Total: {formatNumber(data?.total)} proveedores</span>
            <div className="flex gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="px-3 py-1 border rounded disabled:opacity-40"
              >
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

        <div className="bg-white rounded-lg border border-slate-200 shadow-sm p-5">
          {!detail ? (
            <p className="text-sm text-slate-500">Seleccione un proveedor de la tabla para ver su perfil detallado.</p>
          ) : (
            <div className="space-y-4">
              <div>
                <h2 className="text-base font-bold text-slate-900">{detail.proveedor.razon_social}</h2>
                <p className="text-xs text-slate-500">
                  RUC: {detail.proveedor.ruc || "N/D"} · {detail.proveedor.tipo_proveedor}
                </p>
              </div>
              <div className="grid grid-cols-2 gap-3 text-xs bg-slate-50 p-3 rounded">
                <div>
                  <span className="text-slate-500 block">Monto Acumulado</span>
                  <span className="font-bold text-slate-900">{formatPEN(detail.resumen.monto_total_pen)}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Entidades Contratantes</span>
                  <span className="font-bold text-slate-900">{detail.resumen.entidades_distintas}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Sanciones (CONOSCE)</span>
                  <span className={`font-bold ${detail.proveedor.cantidad_sanciones > 0 ? "text-red-700" : "text-emerald-700"}`}>
                    {detail.proveedor.cantidad_sanciones ?? 0}
                  </span>
                </div>
                <div>
                  <span className="text-slate-500 block">Penalidades (CONOSCE)</span>
                  <span className={`font-bold ${detail.proveedor.cantidad_penalidades > 0 ? "text-amber-700" : "text-emerald-700"}`}>
                    {detail.proveedor.cantidad_penalidades ?? 0}
                  </span>
                </div>
              </div>
              <div>
                <h3 className="text-xs font-semibold uppercase text-slate-600 mb-2">Principales Entidades</h3>
                <ul className="space-y-2 text-xs">
                  {detail.top_entidades.map((e: any) => (
                    <li key={e.entidad_key} className="flex justify-between gap-2 border-b border-slate-100 pb-1">
                      <span className="truncate text-slate-700">{e.nombre}</span>
                      <span className="font-medium shrink-0">{formatPEN(e.monto_pen)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
