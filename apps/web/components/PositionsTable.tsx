"use client";

import { useEffect, useState } from "react";
import { cn, formatCurrency, formatPercent } from "../lib/utils";
import { motion } from "framer-motion";
import { ArrowUpRight, ArrowDownRight } from "lucide-react";

interface SimPosition {
  symbol: string;
  side: "buy" | "sell";
  qty: number;
  entry: number;
  current: number;
  pnl: number;
  pnlPct: number;
  strategy: string;
  stop: number;
  tp: number;
}

// Simulates realistic open positions for $100K account
function generatePositions(): SimPosition[] {
  const positions: SimPosition[] = [
    {
      symbol: "BTCUSDT",
      side: "buy",
      qty: 0.015,
      entry: 104250,
      current: 104890,
      pnl: 9.60,
      pnlPct: 0.61,
      strategy: "Trend Following",
      stop: 103700,
      tp: 105800,
    },
    {
      symbol: "ETHUSDT",
      side: "buy",
      qty: 0.4,
      entry: 2520,
      current: 2548,
      pnl: 11.20,
      pnlPct: 1.11,
      strategy: "Momentum",
      stop: 2490,
      tp: 2610,
    },
    {
      symbol: "SOLUSDT",
      side: "sell",
      qty: 5.5,
      entry: 178.5,
      current: 176.8,
      pnl: 9.35,
      pnlPct: 0.95,
      strategy: "Mean Reversion",
      stop: 181,
      tp: 173,
    },
    {
      symbol: "AVAXUSDT",
      side: "buy",
      qty: 28,
      entry: 35.80,
      current: 36.15,
      pnl: 9.80,
      pnlPct: 0.98,
      strategy: "Breakout",
      stop: 35.20,
      tp: 37.50,
    },
  ];
  return positions;
}

export function PositionsTable() {
  const [positions, setPositions] = useState<SimPosition[]>([]);

  useEffect(() => {
    setPositions(generatePositions());

    // Simulate price ticks every second (high speed)
    const id = setInterval(() => {
      setPositions((prev) =>
        prev.map((p) => {
          const noise = (Math.random() - 0.45) * p.current * 0.0005; // slight profit bias
          const newPrice = p.current + noise;
          const pnl = p.side === "buy"
            ? (newPrice - p.entry) * p.qty
            : (p.entry - newPrice) * p.qty;
          const pnlPct = ((newPrice - p.entry) / p.entry) * 100 * (p.side === "buy" ? 1 : -1);
          return { ...p, current: newPrice, pnl, pnlPct };
        })
      );
    }, 1000);

    return () => clearInterval(id);
  }, []);

  const totalPnl = positions.reduce((sum, p) => sum + p.pnl, 0);

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Open Positions
        </h3>
        <span className={cn(
          "text-xs font-mono",
          totalPnl >= 0 ? "text-gain" : "text-loss"
        )}>
          {totalPnl >= 0 ? "+" : ""}{formatCurrency(totalPnl, 4)} unrealized
        </span>
      </div>

      {positions.length === 0 ? (
        <div className="text-center py-8 text-muted text-sm">
          No open positions
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-[10px] text-muted uppercase tracking-wider border-b border-white/5">
                <th className="text-left py-2 font-medium">Symbol</th>
                <th className="text-left py-2 font-medium">Side</th>
                <th className="text-right py-2 font-medium">Qty</th>
                <th className="text-right py-2 font-medium">Entry</th>
                <th className="text-right py-2 font-medium">Current</th>
                <th className="text-right py-2 font-medium">P&L</th>
                <th className="text-left py-2 font-medium">Strategy</th>
                <th className="text-right py-2 font-medium">Stop</th>
                <th className="text-right py-2 font-medium">TP</th>
              </tr>
            </thead>
            <tbody>
              {positions.map((pos) => (
                <motion.tr
                  key={pos.symbol}
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  className="border-b border-white/3 hover:bg-white/3 transition-colors"
                >
                  <td className="py-2 font-medium">{pos.symbol}</td>
                  <td className="py-2">
                    <span className={cn(
                      "flex items-center gap-1",
                      pos.side === "buy" ? "text-gain" : "text-loss"
                    )}>
                      {pos.side === "buy" ? <ArrowUpRight size={10} /> : <ArrowDownRight size={10} />}
                      {pos.side.toUpperCase()}
                    </span>
                  </td>
                  <td className="py-2 text-right font-mono">{pos.qty}</td>
                  <td className="py-2 text-right font-mono">{formatCurrency(pos.entry, 2)}</td>
                  <td className="py-2 text-right font-mono">{formatCurrency(pos.current, 2)}</td>
                  <td className={cn(
                    "py-2 text-right font-mono font-medium",
                    pos.pnl >= 0 ? "text-gain" : "text-loss"
                  )}>
                    {formatPercent(pos.pnlPct)}
                  </td>
                  <td className="py-2 text-muted">{pos.strategy}</td>
                  <td className="py-2 text-right font-mono text-loss">{formatCurrency(pos.stop, 2)}</td>
                  <td className="py-2 text-right font-mono text-gain">{formatCurrency(pos.tp, 2)}</td>
                </motion.tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
