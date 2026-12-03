import React, { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Building2,
  CheckCircle2,
  Database,
  ExternalLink,
  FileText,
  MapPin,
  Menu,
  Users,
  X,
} from "lucide-react";
import peruGeo from "../assets/peru_departamentos.json";

const PERU_LOGO_PATHS: string[] = ((peruGeo as any).features || []).map((f: any) => {
  const project = ([lon, lat]: number[]) => [
    ((lon + 81.6) / 13.2) * 460,
    ((0.2 - lat) / 18.8) * 620,
  ];
  const ring = (pts: number[][]) =>
    pts.map((p, i) => `${i === 0 ? "M" : "L"}${project(p)[0].toFixed(0)},${project(p)[1].toFixed(0)}`).join(" ") + " Z";
  if (f.geometry.type === "Polygon") return f.geometry.coordinates.map(ring).join(" ");
  if (f.geometry.type === "MultiPolygon") return f.geometry.coordinates.map((poly: number[][][]) => poly.map(ring).join(" ")).join(" ");
  return "";
});

const NAV_GROUPS = [
  {
    title: "Analítica",
    items: [
      { to: "/", label: "Overview", icon: BarChart3 },
      { to: "/proveedores", label: "Proveedores", icon: Users },
      { to: "/entidades", label: "Entidades", icon: Building2 },
      { to: "/contrataciones", label: "Contrataciones", icon: FileText },
      { to: "/geografia", label: "Análisis geográfico", icon: MapPin },
    ],
  },
  {
    title: "Inteligencia",
    items: [{ to: "/anomalias", label: "Anomalías", icon: AlertTriangle }],
  },
  {
    title: "Ingeniería de Datos",
    items: [
      { to: "/pipeline", label: "Data Pipeline", icon: Activity },
      { to: "/calidad", label: "Calidad de datos", icon: CheckCircle2 },
    ],
  },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [open, setOpen] = useState(false);

  return (
    <div className="min-h-screen flex bg-[#F6F8FB]">
      {/* Mobile backdrop */}
      {open && (
        <div
          className="fixed inset-0 z-20 bg-slate-950/50 backdrop-blur-sm lg:hidden"
          onClick={() => setOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 w-64 bg-[#0B1220] text-slate-200 flex flex-col border-r border-slate-800/80 transform transition-transform duration-200 lg:translate-x-0 lg:sticky lg:top-0 lg:h-screen shrink-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="h-16 flex items-center justify-between px-5 border-b border-slate-800/80">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-blue-700 flex items-center justify-center shadow-sm shadow-blue-900/40">
              <svg viewBox="0 0 460 620" className="w-5 h-5 fill-white" aria-hidden="true">
                {PERU_LOGO_PATHS.map((d, idx) => (
                  <path key={idx} d={d} />
                ))}
              </svg>
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white block leading-none">
                CompraClara
              </span>
              <span className="text-[11px] text-slate-400 mt-0.5 block">
                OCDS · Datos Abiertos Perú
              </span>
            </div>
          </div>
          <button onClick={() => setOpen(false)} className="lg:hidden text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-6 overflow-y-auto">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              <p className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {group.title}
              </p>
              <div className="space-y-1">
                {group.items.map(({ to, label, icon: Icon }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={to === "/"}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) =>
                      `flex items-center gap-3 px-3 py-2 rounded-lg text-[13px] font-medium transition-all ${
                        isActive
                          ? "bg-blue-600/90 text-white shadow-sm shadow-blue-950/50"
                          : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-100"
                      }`
                    }
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{label}</span>
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800/80">
          <div className="flex items-center gap-2 text-[11px] text-slate-400">
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span>OECE OCDS + CONOSCE</span>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-14 bg-white/80 backdrop-blur-md border-b border-slate-200/80 sticky top-0 z-10 flex items-center justify-between px-4 lg:px-8">
          <div className="flex items-center gap-3">
            <button onClick={() => setOpen(true)} className="lg:hidden text-slate-700 p-1 rounded hover:bg-slate-100">
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500">
              <Database className="w-3.5 h-3.5 text-blue-700" />
              <span>Data Warehouse · Contrataciones Públicas del Perú</span>
            </div>
          </div>
          <a
            href="/docs"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200/80 transition-colors"
          >
            <span>API Docs</span>
            <ExternalLink className="w-3 h-3" />
          </a>
        </header>
        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-[1400px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
