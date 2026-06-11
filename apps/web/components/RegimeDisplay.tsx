"use client";

import { useStore } from "../lib/store";
import { cn } from "../lib/utils";
import { motion } from "framer-motion";
import { Activity } from "lucide-react";

const REGIME_CONFIG: Record<string, { color: string; strategies: string[]; description: string }> = {
  TRENDING_UP: {
    color: "#1fd18e",
    strategies: ["Trend Following", "Momentum", "Breakout"],
    description: "Strong directional bias detected. Trend and momentum strategies enabled.",
  },
  TRENDING_DOWN: {
    color: "#ff5c7a",
    strategies: ["Trend Following (Short)", "Momentum (Short)", "Breakdown"],
    description: "Bearish trend detected. Short-biased strategies enabled.",
  },
  RANGING: {
    color: "#3d7bff",
    strategies: ["Mean Reversion", "Scalping", "Grid"],
    description: "Low directional conviction. Range-bound strategies enabled.",
  },
  HIGH_VOLATILITY: {
    color: "#f5a623",
    strategies: ["Volatility Breakout", "Straddle"],
    description: "Elevated volatility. Breakout strategies with wider stops enabled.",
  },
  LOW_VOLATILITY: {
    color: "#7c89a0",
    strategies: ["Mean Reversion", "Scalping"],
    description: "Compressed volatility. Tight-range strategies enabled.",
  },
};

export function RegimeDisplay() {
  const { regime, regimeProbabilities } = useStore();
  const config = REGIME_CONFIG[regime] ?? REGIME_CONFIG.RANGING;

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Market Regime
        </h3>
        <Activity size={14} style={{ color: config.color }} />
      </div>

      {/* Current regime */}
      <div className="flex items-center gap-3 mb-4">
        <motion.div
          className="w-3 h-3 rounded-full"
          style={{ backgroundColor: config.color }}
          animate={{ boxShadow: [`0 0 0px ${config.color}`, `0 0 12px ${config.color}`, `0 0 0px ${config.color}`] }}
          transition={{ duration: 2, repeat: Infinity }}
        />
        <span className="text-lg font-mono font-bold" style={{ color: config.color }}>
          {regime.replace(/_/g, " ")}
        </span>
      </div>

      <p className="text-xs text-muted mb-4">{config.description}</p>

      {/* Probabilities */}
      <div className="space-y-2 mb-4">
        {Object.entries(regimeProbabilities).map(([key, prob]) => (
          <div key={key} className="flex items-center gap-2">
            <span className="text-[10px] text-muted w-20 capitalize">
              {key.replace(/_/g, " ")}
            </span>
            <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${prob * 100}%` }}
                transition={{ duration: 0.6 }}
                className="h-full rounded-full"
                style={{ backgroundColor: config.color }}
                // opacity varies by probability
              />
            </div>
            <span className="text-[10px] font-mono text-muted w-10 text-right">
              {(prob * 100).toFixed(0)}%
            </span>
          </div>
        ))}
      </div>

      {/* Active strategies */}
      <div className="border-t border-white/5 pt-3">
        <p className="text-[10px] text-muted uppercase tracking-wide mb-2">Active Strategies</p>
        <div className="flex flex-wrap gap-1.5">
          {config.strategies.map((s) => (
            <span
              key={s}
              className="text-[10px] px-2 py-0.5 rounded-full border border-white/10 text-white/70"
            >
              {s}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
