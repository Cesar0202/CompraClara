import React from "react";
import { LucideIcon } from "lucide-react";

interface KpiCardProps {
  title: string;
  value: string;
  subtitle?: string;
  icon?: LucideIcon;
  accent?: "blue" | "green" | "amber" | "slate";
}

const ACCENT_STYLES = {
  blue: "bg-blue-50 text-blue-700",
  green: "bg-emerald-50 text-emerald-700",
  amber: "bg-amber-50 text-amber-700",
  slate: "bg-slate-100 text-slate-700",
};

export const KpiCard: React.FC<KpiCardProps> = ({
  title,
  value,
  subtitle,
}) => {
  return (
    <div className="bg-white rounded-xl border border-slate-200/80 p-5 shadow-sm hover:shadow-md transition-shadow flex flex-col justify-between">
      <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 leading-snug">
        {title}
      </p>
      <div className="mt-3">
        <p className="text-2xl font-bold tracking-tight text-slate-900 tabular-nums">{value}</p>
        <p className="mt-1 text-xs text-slate-400 tabular-nums min-h-[16px]">
          {subtitle || "\u00A0"}
        </p>
      </div>
    </div>
  );
};
