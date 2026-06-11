/**
 * Client for the live trader API (connects to the Python backend).
 * Falls back gracefully if the API isn't running.
 */

const LIVE_API = process.env.NEXT_PUBLIC_LIVE_API_URL ?? "http://localhost:8000";

async function fetchLive<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(`${LIVE_API}${path}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    return res.json();
  } catch {
    return null;
  }
}

export interface LiveAccount {
  equity: number;
  cash: number;
  buying_power: number;
  portfolio_value: number;
  status: string;
  trading_blocked: boolean;
}

export interface LivePosition {
  symbol: string;
  qty: number;
  side: string;
  avg_entry: number;
  current_price: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  market_value: number;
}

export interface LiveTrade {
  timestamp: string;
  symbol: string;
  side: string;
  qty: number;
  entry_price: number;
  stop_price: number;
  take_profit: number;
  confidence: number;
  strategy: string;
  regime: string;
  rationale: string;
  risk_dollars: number;
  order_id: string;
  status: string;
  mode: string;
}

export interface LiveConfig {
  mode: string;
  symbols: string[];
  timeframe: string;
  risk_per_trade: number;
  max_daily_loss: number;
  max_positions: number;
  confidence_threshold: number;
  check_interval: number;
}

export const liveApi = {
  getAccount: () => fetchLive<LiveAccount>("/api/v1/account"),
  getPositions: () => fetchLive<LivePosition[]>("/api/v1/positions"),
  getOrders: (limit = 20) => fetchLive<any[]>(`/api/v1/orders?limit=${limit}`),
  getTrades: () => fetchLive<LiveTrade[]>("/api/v1/trades"),
  getConfig: () => fetchLive<LiveConfig>("/api/v1/config"),
  killSwitch: () => fetchLive<any>("/api/v1/control/kill-switch"),
  isAvailable: async (): Promise<boolean> => {
    const health = await fetchLive<{ status: string }>("/health");
    return health?.status === "ok";
  },
};
