"use client";

import { useEffect } from "react";
import { useStore, TradeSignal } from "../lib/store";
import { timeAgo, cn } from "../lib/utils";
import { motion, AnimatePresence } from "framer-motion";
import { ArrowUpRight, ArrowDownRight, XCircle, CheckCircle2 } from "lucide-react";

// Generate realistic-looking signals for demo
function generateSignal(): TradeSignal {
  const symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "AVAXUSDT", "ADAUSDT"];
  const strategies = ["Trend Following", "Momentum", "Breakout", "Mean Reversion", "Scalping"];
  const rejectionReasons = [
    "EV < cost margin",
    "Confidence below threshold",
    "Daily DD limit proximity",
    "Correlated exposure too high",
    "Data staleness > 500ms",
    "Blackout: high-impact event in 15m",
  ];

  const confidence = Math.floor(Math.random() * 20) + 80; // 80-100 (ultra high quality)
  const executed = confidence >= 95;
  const side = Math.random() > 0.5 ? "buy" : "sell";
  const sym = symbols[Math.floor(Math.random() * symbols.length)];

  return {
    id: Math.random().toString(36).slice(2),
    symbol: sym,
    side: side as "buy" | "sell",
    confidence,
    strategy: strategies[Math.floor(Math.random() * strategies.length)],
    decision: executed ? "executed" : "rejected",
    reason: executed ? undefined : rejectionReasons[Math.floor(Math.random() * rejectionReasons.length)],
    timestamp: Date.now() - Math.floor(Math.random() * 300000),
  };
}

export function SignalsFeed() {
  const { signals, addSignal } = useStore();

  // Simulate signals arriving (high speed — every 3-8s)
  useEffect(() => {
    // Seed initial signals
    for (let i = 0; i < 10; i++) {
      addSignal(generateSignal());
    }

    const id = setInterval(() => {
      addSignal(generateSignal());
    }, 3000 + Math.random() * 5000); // Every 3-8s

    return () => clearInterval(id);
  }, []);

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Recent Signals
        </h3>
        <span className="text-[10px] text-muted font-mono">
          {signals.filter((s) => s.decision === "executed").length} executed
        </span>
      </div>

      <div className="space-y-1.5 max-h-[300px] overflow-y-auto">
        <AnimatePresence initial={false}>
          {signals.slice(0, 12).map((signal) => (
            <motion.div
              key={signal.id}
              initial={{ opacity: 0, height: 0, y: -10 }}
              animate={{ opacity: 1, height: "auto", y: 0 }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.2 }}
              className={cn(
                "flex items-center gap-2 py-2 px-2 rounded-lg text-xs border",
                signal.decision === "executed"
                  ? "border-gain/10 bg-gain/5"
                  : "border-white/5 bg-white/2"
              )}
            >
              {/* Direction icon */}
              {signal.side === "buy" ? (
                <ArrowUpRight size={14} className="text-gain shrink-0" />
              ) : (
                <ArrowDownRight size={14} className="text-loss shrink-0" />
              )}

              {/* Symbol & Strategy */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-1.5">
                  <span className="font-medium">{signal.symbol}</span>
                  <span className="text-[10px] text-muted">{signal.strategy}</span>
                </div>
                {signal.reason && (
                  <p className="text-[10px] text-muted truncate">
                    {signal.reason}
                  </p>
                )}
              </div>

              {/* Confidence */}
              <span
                className={cn(
                  "font-mono text-[11px] shrink-0",
                  signal.confidence >= 62 ? "text-teal" : "text-muted"
                )}
              >
                {signal.confidence}%
              </span>

              {/* Status icon */}
              {signal.decision === "executed" ? (
                <CheckCircle2 size={12} className="text-gain shrink-0" />
              ) : (
                <XCircle size={12} className="text-muted shrink-0" />
              )}

              {/* Time */}
              <span className="text-[10px] text-muted shrink-0 w-12 text-right">
                {timeAgo(signal.timestamp)}
              </span>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
