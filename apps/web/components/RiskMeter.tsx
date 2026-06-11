"use client";

import { motion } from "framer-motion";
import { riskColor } from "../lib/utils";
import { Shield, AlertTriangle } from "lucide-react";

interface RiskMeterProps {
  score: number;
  dailyDdUsed: number;
  weeklyDdUsed: number;
  consecutiveLosses?: number;
}

export function RiskMeter({ score, dailyDdUsed, weeklyDdUsed, consecutiveLosses = 0 }: RiskMeterProps) {
  const c = riskColor(score);
  const isWarning = score >= 55;
  const isDanger = score >= 80;

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Risk Meter
        </h3>
        {isDanger && (
          <AlertTriangle size={14} className="text-loss animate-pulse" />
        )}
        {isWarning && !isDanger && (
          <Shield size={14} className="text-amber" />
        )}
      </div>

      {/* Main gauge */}
      <div className="flex items-baseline gap-2 mb-4">
        <motion.span
          key={score}
          initial={{ opacity: 0.5, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-4xl font-bold font-mono"
          style={{ color: c }}
        >
          {Math.round(score)}
        </motion.span>
        <span className="text-muted text-sm">/ 100</span>
      </div>

      {/* Risk bars */}
      <div className="space-y-3">
        <RiskBar label="Daily DD" pct={dailyDdUsed} limit={3} />
        <RiskBar label="Weekly DD" pct={weeklyDdUsed} limit={7} />
        <RiskBar label="Consec. Losses" pct={consecutiveLosses / 5} limit={5} isCount count={consecutiveLosses} />
      </div>

      {/* Status */}
      <div className="mt-4 pt-3 border-t border-white/5">
        <div className="flex items-center gap-2">
          <div
            className="w-2 h-2 rounded-full"
            style={{ backgroundColor: c, boxShadow: `0 0 6px ${c}` }}
          />
          <span className="text-xs text-muted">
            {isDanger ? "CRITICAL — Capital preservation may activate" :
             isWarning ? "ELEVATED — Approaching limits" :
             "HEALTHY — Within all guardrails"}
          </span>
        </div>
      </div>
    </div>
  );
}

function RiskBar({
  label,
  pct,
  limit,
  isCount = false,
  count,
}: {
  label: string;
  pct: number;
  limit: number;
  isCount?: boolean;
  count?: number;
}) {
  const widthPct = Math.min(pct * 100, 100);
  const c = riskColor(widthPct);

  return (
    <div className="space-y-1">
      <div className="flex justify-between text-[10px]">
        <span className="text-muted">{label}</span>
        <span className="font-mono" style={{ color: c }}>
          {isCount ? `${count}/${limit}` : `${(pct * 100).toFixed(1)}% / ${limit}%`}
        </span>
      </div>
      <div className="h-1.5 bg-white/5 rounded-full overflow-hidden">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${widthPct}%` }}
          transition={{ duration: 0.6, ease: "easeOut" }}
          className="h-full rounded-full"
          style={{ backgroundColor: c }}
        />
      </div>
    </div>
  );
}
