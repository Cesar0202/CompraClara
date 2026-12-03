const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export async function fetchApi<T>(path: string, params?: Record<string, string | number | undefined | null>): Promise<T> {
  const url = new URL(`${API_BASE}${path}`, window.location.origin);
  if (params) {
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        url.searchParams.set(k, String(v));
      }
    });
  }
  const resp = await fetch(url.toString());
  if (!resp.ok) {
    throw new Error(`API Error ${resp.status}: ${await resp.text()}`);
  }
  return resp.json();
}

export function formatPEN(amount: number | null | undefined): string {
  if (amount === null || amount === undefined) return "N/D";
  return new Intl.NumberFormat("es-PE", {
    style: "currency",
    currency: "PEN",
    maximumFractionDigits: 2,
  }).format(amount);
}

export function formatCompactPEN(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || Number.isNaN(amount)) return "S/ 0";
  if (amount >= 1e9) return `S/ ${(amount / 1e9).toFixed(2)} B`;
  if (amount >= 1e6) return `S/ ${(amount / 1e6).toFixed(2)} M`;
  if (amount >= 1e3) return `S/ ${(amount / 1e3).toFixed(1)} K`;
  return `S/ ${amount.toFixed(0)}`;
}

export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return "0";
  return new Intl.NumberFormat("es-PE").format(n);
}
