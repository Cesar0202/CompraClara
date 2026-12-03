import React, { useMemo, useState } from "react";
import peruGeo from "../assets/peru_departamentos.json";
import { formatCompactPEN, formatNumber, formatPEN } from "../services/api";

export interface DeptMetric {
  departamento: string;
  cantidad_adjudicaciones: number;
  cantidad_procedimientos: number;
  cantidad_proveedores: number;
  cantidad_entidades: number;
  monto_total_pen: number;
}

interface PeruMapProps {
  data: DeptMetric[];
  selectedDepto: string;
  onSelectDepto: (depto: string) => void;
  metric: "monto" | "cantidad";
}

function normalizeName(name: string): string {
  return name
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .trim()
    .toUpperCase();
}

// Equirectangular projection tuned for Peru (lon: -81.6 to -68.4, lat: -18.6 to 0.2)
const LON_MIN = -81.6;
const LON_MAX = -68.4;
const LAT_MIN = -18.6;
const LAT_MAX = 0.2;
const WIDTH = 460;
const HEIGHT = 620;

function project([lon, lat]: number[]): [number, number] {
  const x = ((lon - LON_MIN) / (LON_MAX - LON_MIN)) * WIDTH;
  const y = ((LAT_MAX - lat) / (LAT_MAX - LAT_MIN)) * HEIGHT;
  return [x, y];
}

function ringToPath(ring: number[][]): string {
  return (
    ring
      .map((pt, idx) => {
        const [x, y] = project(pt);
        return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ") + " Z"
  );
}

function geometryToPath(geometry: { type: string; coordinates: any }): string {
  if (geometry.type === "Polygon") {
    return geometry.coordinates.map((ring: number[][]) => ringToPath(ring)).join(" ");
  }
  if (geometry.type === "MultiPolygon") {
    return geometry.coordinates
      .map((poly: number[][][]) => poly.map((ring: number[][]) => ringToPath(ring)).join(" "))
      .join(" ");
  }
  return "";
}

function getFillColor(value: number, maxVal: number, isSelected: boolean): string {
  if (isSelected) return "#F59E0B";
  if (!value || maxVal <= 0) return "#E2E8F0";
  const ratio = Math.pow(value / maxVal, 0.45); // power scale so non-Lima depts are distinguishable
  if (ratio > 0.75) return "#1E3A8A";
  if (ratio > 0.5) return "#1D4ED8";
  if (ratio > 0.28) return "#3B82F6";
  if (ratio > 0.12) return "#93C5FD";
  return "#DBEAFE";
}

export const PeruMap: React.FC<PeruMapProps> = ({
  data,
  selectedDepto,
  onSelectDepto,
  metric,
}) => {
  const [hovered, setHovered] = useState<{
    name: string;
    x: number;
    y: number;
    stats?: DeptMetric;
  } | null>(null);

  const statsMap = useMemo(() => {
    const map = new Map<string, DeptMetric>();
    data.forEach((d) => {
      map.set(normalizeName(d.departamento), d);
    });
    return map;
  }, [data]);

  const maxVal = useMemo(() => {
    let m = 0;
    data.forEach((d) => {
      if (normalizeName(d.departamento) === "NO ESPECIFICADO") return;
      const v = metric === "monto" ? d.monto_total_pen : d.cantidad_adjudicaciones;
      if (v > m) m = v;
    });
    return m;
  }, [data, metric]);

  const features = (peruGeo as any).features as Array<{
    properties: { NOMBDEP: string };
    geometry: { type: string; coordinates: any };
  }>;

  const selectedNorm = normalizeName(selectedDepto);

  return (
    <div className="relative flex flex-col items-center">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        className="w-full max-w-[440px] h-auto select-none"
        role="img"
        aria-label="Mapa coroplético del Perú por departamentos"
      >
        {features.map((feat) => {
          const rawName = feat.properties.NOMBDEP;
          const norm = normalizeName(rawName);
          const stats = statsMap.get(norm);
          const val = stats
            ? metric === "monto"
              ? stats.monto_total_pen
              : stats.cantidad_adjudicaciones
            : 0;
          const isSelected = selectedNorm === norm;
          const pathD = geometryToPath(feat.geometry);

          return (
            <path
              key={rawName}
              d={pathD}
              fill={getFillColor(val, maxVal, isSelected)}
              stroke={isSelected ? "#0F172A" : "#FFFFFF"}
              strokeWidth={isSelected ? 1.8 : 0.8}
              className="cursor-pointer transition-opacity hover:opacity-85"
              onClick={() => onSelectDepto(isSelected ? "" : (stats?.departamento || rawName))}
              onMouseMove={(e) => {
                const rect = e.currentTarget.ownerSVGElement?.getBoundingClientRect();
                if (!rect) return;
                setHovered({
                  name: stats?.departamento || rawName,
                  x: e.clientX - rect.left,
                  y: e.clientY - rect.top,
                  stats,
                });
              }}
              onMouseLeave={() => setHovered(null)}
            />
          );
        })}
      </svg>

      {hovered && (
        <div
          className="pointer-events-none absolute z-20 bg-slate-900 text-white rounded-lg px-3 py-2 text-xs shadow-lg min-w-[190px]"
          style={{
            left: Math.min(hovered.x + 14, 260),
            top: Math.max(hovered.y - 10, 8),
          }}
        >
          <p className="font-semibold text-white">{hovered.name}</p>
          {hovered.stats ? (
            <div className="mt-1 space-y-0.5 text-slate-300 tabular-nums">
              <p>Monto: <span className="text-white font-medium">{formatPEN(hovered.stats.monto_total_pen)}</span></p>
              <p>Adjudicaciones: <span className="text-white font-medium">{formatNumber(hovered.stats.cantidad_adjudicaciones)}</span></p>
              <p>Proveedores: <span className="text-white font-medium">{formatNumber(hovered.stats.cantidad_proveedores)}</span></p>
            </div>
          ) : (
            <p className="mt-1 text-slate-400">Sin registros en el periodo</p>
          )}
        </div>
      )}

      {/* Color Legend */}
      <div className="mt-3 flex items-center gap-2 text-[11px] text-slate-500">
        <span>Menor</span>
        <div className="flex h-2.5 w-32 rounded overflow-hidden border border-slate-200">
          <div className="flex-1 bg-[#DBEAFE]" />
          <div className="flex-1 bg-[#93C5FD]" />
          <div className="flex-1 bg-[#3B82F6]" />
          <div className="flex-1 bg-[#1D4ED8]" />
          <div className="flex-1 bg-[#1E3A8A]" />
        </div>
        <span>Mayor ({metric === "monto" ? formatCompactPEN(maxVal) : formatNumber(maxVal)})</span>
      </div>
    </div>
  );
};
