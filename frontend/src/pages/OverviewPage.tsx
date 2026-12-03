import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  Treemap,
  XAxis,
  YAxis,
} from "recharts";
import { Building2, Coins, FileCheck2, RotateCcw, TrendingUp, Users } from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { fetchApi, formatCompactPEN, formatNumber, formatPEN } from "../services/api";

interface OverviewResponse {
  kpis: {
    monto_total_pen: number;
    total_adjudicaciones: number;
    total_proveedores: number;
    total_entidades: number;
    promedio_adjudicacion: number;
  };
  distribucion_objeto: { objeto_contractual: string; cantidad: number; monto_pen: number }[];
  evolucion_mensual: { periodo: string; cantidad: number; monto_pen: number }[];
  distribucion_geografica: { departamento: string; cantidad: number; monto_pen: number }[];
  distribucion_procedimiento?: { tipo_procedimiento: string; cantidad: number; monto_pen: number }[];
  competencia_postores?: { rango_postores: string; cantidad: number; monto_pen: number }[];
  variacion_referencial?: { rango_variacion: string; cantidad: number; monto_pen: number }[];
  filtros_disponibles: {
    anios: number[];
    departamentos: string[];
    objetos_contractuales: string[];
    tipos_procedimiento: string[];
  };
}

const DONUT_COLORS = ["#1E3A8A", "#2563EB", "#10B981", "#F59E0B", "#64748B"];

const TreemapTile: React.FC<any> = (props) => {
  const { depth, x, y, width, height, name, size, value, fill } = props;
  if (depth === 0 || !width || !height || width < 4 || height < 4) return <g />;
  const amount = Number(size ?? value ?? 0);
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} fill={fill || "#1E3A8A"} rx={4} stroke="#FFFFFF" strokeWidth={1.5} />
      {width > 70 && height > 36 && (
        <>
          <text x={x + 8} y={y + 18} fill="#FFFFFF" fontSize={11} fontWeight={600}>
            {String(name || "").length > Math.floor(width / 7)
              ? String(name || "").slice(0, Math.floor(width / 7)) + "…"
              : name}
          </text>
          <text x={x + 8} y={y + 34} fill="#E2E8F0" fontSize={10}>
            {formatCompactPEN(amount)}
          </text>
        </>
      )}
    </g>
  );
};

export const OverviewPage: React.FC = () => {
  const [anio, setAnio] = useState<string>("");
  const [departamento, setDepartamento] = useState<string>("");
  const [objeto, setObjeto] = useState<string>("");
  const [tipo, setTipo] = useState<string>("");

  const hasFilters = Boolean(anio || departamento || objeto || tipo);

  const { data, isLoading, error } = useQuery<OverviewResponse>({
    queryKey: ["overview", anio, departamento, objeto, tipo],
    queryFn: () =>
      fetchApi("/overview", {
        anio: anio || undefined,
        departamento: departamento || undefined,
        objeto_contractual: objeto || undefined,
        tipo_procedimiento: tipo || undefined,
      }),
  });

  if (isLoading) {
    return (
      <div className="space-y-6 animate-pulse">
        <div className="h-8 w-72 bg-slate-200 rounded" />
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="h-28 bg-white rounded-xl border border-slate-200" />
          ))}
        </div>
        <div className="h-80 bg-white rounded-xl border border-slate-200" />
      </div>
    );
  }
  if (error || !data) return <div className="text-sm text-red-600 py-8">Error al cargar el resumen nacional.</div>;

  const {
    kpis,
    distribucion_objeto,
    evolucion_mensual,
    distribucion_geografica,
    distribucion_procedimiento = [],
    competencia_postores = [],
    variacion_referencial = [],
    filtros_disponibles,
  } = data;
  const totalObjetoMonto = distribucion_objeto.reduce((acc, item) => acc + item.monto_pen, 0) || 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">Resumen Nacional de Contrataciones</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Indicadores agregados en tiempo real desde el Data Warehouse (moneda: PEN)
          </p>
        </div>
        {hasFilters && (
          <button
            onClick={() => {
              setAnio("");
              setDepartamento("");
              setObjeto("");
              setTipo("");
            }}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-700 bg-white border border-slate-200 rounded-lg hover:bg-slate-50 shadow-sm self-start sm:self-auto"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Limpiar filtros
          </button>
        )}
      </div>

      {/* Filters */}
      <div className="bg-white p-4 rounded-xl border border-slate-200/80 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">Año</label>
          <select
            value={anio}
            onChange={(e) => setAnio(e.target.value)}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm bg-slate-50/60 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
          >
            <option value="">Todos los años</option>
            {filtros_disponibles.anios.map((a) => (
              <option key={a} value={a}>{a}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">Departamento</label>
          <select
            value={departamento}
            onChange={(e) => setDepartamento(e.target.value)}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm bg-slate-50/60 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
          >
            <option value="">Todos los departamentos</option>
            {filtros_disponibles.departamentos.map((d) => (
              <option key={d} value={d}>{d}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">Objeto Contractual</label>
          <select
            value={objeto}
            onChange={(e) => setObjeto(e.target.value)}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm bg-slate-50/60 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
          >
            <option value="">Todos los objetos</option>
            {filtros_disponibles.objetos_contractuales.map((o) => (
              <option key={o} value={o}>{o}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-[11px] font-medium text-slate-500 mb-1">Tipo de Procedimiento</label>
          <select
            value={tipo}
            onChange={(e) => setTipo(e.target.value)}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm bg-slate-50/60 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20 focus:border-blue-600"
          >
            <option value="">Todos los procedimientos</option>
            {filtros_disponibles.tipos_procedimiento.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>
      </div>

      {/* KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard
          title="Monto Adjudicado"
          value={formatCompactPEN(kpis.monto_total_pen)}
          subtitle={formatPEN(kpis.monto_total_pen)}
          icon={Coins}
          accent="blue"
        />
        <KpiCard
          title="Adjudicaciones"
          value={formatNumber(kpis.total_adjudicaciones)}
          subtitle="Registros válidos"
          icon={FileCheck2}
          accent="green"
        />
        <KpiCard
          title="Proveedores Únicos"
          value={formatNumber(kpis.total_proveedores)}
          subtitle="Adjudicatarios"
          icon={Users}
          accent="slate"
        />
        <KpiCard
          title="Entidades"
          value={formatNumber(kpis.total_entidades)}
          subtitle="Compradoras públicas"
          icon={Building2}
          accent="slate"
        />
        <KpiCard
          title="Ticket Promedio"
          value={formatCompactPEN(kpis.promedio_adjudicacion)}
          subtitle={formatPEN(kpis.promedio_adjudicacion)}
          icon={TrendingUp}
          accent="amber"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Evolución Mensual del Monto Adjudicado</h2>
              <p className="text-xs text-slate-500">Tendencia agregada por periodo mensual (PEN)</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={evolucion_mensual} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <defs>
                  <linearGradient id="montoGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#1E3A8A" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#1E3A8A" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="periodo" tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
                <YAxis
                  tickFormatter={(v) => formatCompactPEN(v)}
                  tick={{ fontSize: 11, fill: "#64748B" }}
                  axisLine={false}
                  tickLine={false}
                  width={76}
                />
                <Tooltip
                  contentStyle={{
                    borderRadius: "10px",
                    border: "1px solid #E2E8F0",
                    boxShadow: "0 10px 15px -3px rgba(0,0,0,0.08)",
                    fontSize: "12px",
                  }}
                  formatter={(v: number) => [formatPEN(v), "Monto Adjudicado"]}
                />
                <Area
                  type="monotone"
                  dataKey="monto_pen"
                  stroke="#1E3A8A"
                  strokeWidth={2.5}
                  fill="url(#montoGrad)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm flex flex-col">
          <div className="mb-3">
            <h2 className="text-sm font-semibold text-slate-900">Objeto Contractual</h2>
            <p className="text-xs text-slate-500">Participación sobre el gasto total</p>
          </div>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={distribucion_objeto}
                  dataKey="monto_pen"
                  nameKey="objeto_contractual"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={78}
                  paddingAngle={3}
                >
                  {distribucion_objeto.map((_, idx) => (
                    <Cell key={idx} fill={DONUT_COLORS[idx % DONUT_COLORS.length]} stroke="none" />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    borderRadius: "10px",
                    border: "1px solid #E2E8F0",
                    fontSize: "12px",
                  }}
                  formatter={(v: number) => formatPEN(v)}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 space-y-2.5">
            {distribucion_objeto.map((item, idx) => {
              const pct = ((item.monto_pen / totalObjetoMonto) * 100).toFixed(1);
              return (
                <div key={item.objeto_contractual} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span
                      className="w-2.5 h-2.5 rounded-full shrink-0"
                      style={{ backgroundColor: DONUT_COLORS[idx % DONUT_COLORS.length] }}
                    />
                    <span className="font-medium text-slate-700">{item.objeto_contractual}</span>
                  </div>
                  <div className="text-right tabular-nums">
                    <span className="font-semibold text-slate-900">{pct}%</span>
                    <span className="text-slate-400 ml-2">{formatCompactPEN(item.monto_pen)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Top Departments */}
      <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
        <div className="mb-4">
          <h2 className="text-sm font-semibold text-slate-900">Top Departamentos por Monto Adjudicado</h2>
          <p className="text-xs text-slate-500">Distribución territorial acumulada (PEN)</p>
        </div>
        <div className="h-80">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={distribucion_geografica} layout="vertical" margin={{ left: 20, right: 20 }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#E2E8F0" />
              <XAxis
                type="number"
                tickFormatter={(v) => formatCompactPEN(v)}
                tick={{ fontSize: 11, fill: "#64748B" }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="departamento"
                width={130}
                tick={{ fontSize: 11, fill: "#334155", fontWeight: 500 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                contentStyle={{
                  borderRadius: "10px",
                  border: "1px solid #E2E8F0",
                  fontSize: "12px",
                }}
                formatter={(v: number) => [formatPEN(v), "Monto Adjudicado"]}
              />
              <Bar dataKey="monto_pen" fill="#2563EB" radius={[0, 6, 6, 0]} barSize={18} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Competencia y Tipo de Procedimiento */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Competencia por N° de Postores</h2>
            <p className="text-xs text-slate-500">Cantidad de adjudicaciones según número de postores participantes</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={competencia_postores}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
                <XAxis dataKey="rango_postores" tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: "10px", border: "1px solid #E2E8F0", fontSize: "12px" }}
                  formatter={(v: number, name: string) =>
                    name === "monto_pen" ? [formatPEN(v), "Monto"] : [formatNumber(v), "Adjudicaciones"]
                  }
                />
                <Bar dataKey="cantidad" name="Adjudicaciones" fill="#0F766E" radius={[6, 6, 0, 0]} barSize={32} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
          <div className="mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Gasto por Tipo de Procedimiento (Treemap)</h2>
            <p className="text-xs text-slate-500">Proporción del presupuesto adjudicado según mecanismo (PEN)</p>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <Treemap
                data={distribucion_procedimiento.map((d, idx) => ({
                  name: d.tipo_procedimiento,
                  size: d.monto_pen,
                  cantidad: d.cantidad,
                  fill: ["#1E3A8A", "#2563EB", "#0F766E", "#4F46E5", "#0284C7", "#D97706", "#475569", "#64748B"][idx % 8],
                }))}
                dataKey="size"
                stroke="#FFFFFF"
                content={<TreemapTile />}
              >
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null;
                    const p = payload[0].payload;
                    return (
                      <div className="bg-slate-900 text-white rounded-lg px-3 py-2 text-xs shadow-lg">
                        <p className="font-semibold">{p.name}</p>
                        <p className="text-slate-300 mt-1 tabular-nums">{formatPEN(p.size)}</p>
                        <p className="text-slate-400 tabular-nums">{formatNumber(p.cantidad)} adjudicaciones</p>
                      </div>
                    );
                  }}
                />
              </Treemap>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Variación Referencial vs Adjudicado */}
      <div className="bg-white p-6 rounded-xl border border-slate-200/80 shadow-sm">
        <div className="mb-4">
          <h2 className="text-sm font-semibold text-slate-900">Variación Referencial vs. Adjudicado</h2>
          <p className="text-xs text-slate-500">Distribución de ahorro o exceso frente al valor referencial estimado (cuando está disponible)</p>
        </div>
        <div className="h-60">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={variacion_referencial}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#E2E8F0" />
              <XAxis dataKey="rango_variacion" tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
              <YAxis tick={{ fontSize: 11, fill: "#64748B" }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{ borderRadius: "10px", border: "1px solid #E2E8F0", fontSize: "12px" }}
                formatter={(v: number) => [formatNumber(v), "Adjudicaciones"]}
              />
              <Bar dataKey="cantidad" name="Adjudicaciones" fill="#D97706" radius={[6, 6, 0, 0]} barSize={40} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};
