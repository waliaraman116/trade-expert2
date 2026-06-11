import { create } from "zustand";

export type TradingMode = "paper" | "live";
export type Regime = "TRENDING_UP" | "TRENDING_DOWN" | "RANGING" | "HIGH_VOLATILITY" | "LOW_VOLATILITY";

export interface TradeSignal {
  id: string;
  symbol: string;
  side: "buy" | "sell";
  confidence: number;
  strategy: string;
  decision: "executed" | "rejected";
  reason?: string;
  timestamp: number;
  entry_price?: number;
  stop_price?: number;
  take_profit?: number;
}

export interface OpenPosition {
  symbol: string;
  side: "buy" | "sell";
  qty: number;
  avg_entry: number;
  current_price: number;
  unrealized_pnl: number;
  unrealized_pct: number;
  stop_price?: number;
  tp_price?: number;
  strategy: string;
}

interface PlatformState {
  // Mode
  mode: TradingMode;
  setMode: (m: TradingMode) => void;

  // Account
  equity: number;
  cash: number;
  capitalTier: number;
  preservationMode: boolean;
  isHalted: boolean;

  // Risk
  riskScore: number;
  dailyDdUsed: number;
  weeklyDdUsed: number;
  consecutiveLosses: number;

  // Regime
  regime: Regime;
  regimeProbabilities: Record<string, number>;

  // Confidence
  latestConfidence: number;
  avgConfidence: number;
  confidenceThreshold: number;

  // Signals
  signals: TradeSignal[];
  addSignal: (s: TradeSignal) => void;

  // Positions
  positions: OpenPosition[];
  setPositions: (p: OpenPosition[]) => void;

  // Navigation
  activeTab: string;
  setActiveTab: (tab: string) => void;

  // Sidebar
  sidebarOpen: boolean;
  toggleSidebar: () => void;

  // Updates
  updateEquity: (e: number) => void;
  updateRisk: (r: Partial<{ riskScore: number; dailyDdUsed: number; weeklyDdUsed: number }>) => void;
  updateRegime: (r: Regime, probs: Record<string, number>) => void;
}

export const useStore = create<PlatformState>((set) => ({
  mode: "paper",
  setMode: (m) => set({ mode: m }),

  equity: 100000,
  cash: 96200,
  capitalTier: 3,
  preservationMode: false,
  isHalted: false,

  riskScore: 12,
  dailyDdUsed: 0.002,
  weeklyDdUsed: 0.004,
  consecutiveLosses: 0,

  regime: "TRENDING_UP",
  regimeProbabilities: { trending_up: 0.65, ranging: 0.2, high_vol: 0.15 },

  latestConfidence: 96,
  avgConfidence: 94,
  confidenceThreshold: 95,

  signals: [],
  addSignal: (s) => set((state) => ({ signals: [s, ...state.signals].slice(0, 50) })),

  positions: [],
  setPositions: (p) => set({ positions: p }),

  activeTab: "command-center",
  setActiveTab: (tab) => set({ activeTab: tab }),

  sidebarOpen: true,
  toggleSidebar: () => set((state) => ({ sidebarOpen: !state.sidebarOpen })),

  updateEquity: (e) => set({ equity: e }),
  updateRisk: (r) => set((state) => ({ ...state, ...r })),
  updateRegime: (r, probs) => set({ regime: r, regimeProbabilities: probs }),
}));
