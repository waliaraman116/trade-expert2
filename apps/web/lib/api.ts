// Typed REST client. In production these types are generated from the OpenAPI schema
// into packages/shared-types; hand-written here for the scaffold.

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface Account {
  id: string;
  mode: "paper" | "live";
  equity: string;
  cash: string;
  capital_tier: number;
  preservation_mode: boolean;
  is_halted: boolean;
}

export interface Position {
  symbol: string;
  side: "buy" | "sell";
  qty: string;
  avg_entry: string;
  unrealized: string;
  stop_price?: string | null;
  tp_price?: string | null;
}

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("access") : null;
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body?.error?.message ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getAccount: (id: string) => http<Account>(`/api/v1/accounts/${id}`),
  getPositions: (id: string) => http<Position[]>(`/api/v1/accounts/${id}/positions`),
  getEquityCurve: (id: string, interval = "1h") =>
    http<{ points: { ts: string; equity: string }[] }>(
      `/api/v1/accounts/${id}/equity-curve?interval=${interval}`,
    ),
  killSwitch: (scope: "account" | "global" = "account") =>
    http(`/api/v1/control/kill-switch`, { method: "POST", body: JSON.stringify({ scope }) }),
};
