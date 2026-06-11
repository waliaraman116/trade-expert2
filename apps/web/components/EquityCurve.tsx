"use client";

import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis, ReferenceLine } from "recharts";
import { motion } from "framer-motion";
import { formatCurrency, formatPercent } from "../lib/utils";

export interface EquityPoint {
  ts: string;
  equity: number;
}

interface EquityCurveProps {
  data: EquityPoint[];
  starting: number;
}

export function EquityCurve({ data, starting }: EquityCurveProps) {
  const last = data.at(-1)?.equity ?? starting;
  const up = last >= starting;
  const stroke = up ? "#1FD18E" : "#FF5C7A";
  const pnl = last - starting;
  const pnlPct = ((last - starting) / starting) * 100;
  const maxEquity = Math.max(...data.map((d) => d.equity));
  const drawdown = ((maxEquity - last) / maxEquity) * 100;

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Equity Curve
        </h3>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <motion.p
              key={last}
              initial={{ opacity: 0.5, y: 2 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-lg font-mono font-bold"
              style={{ color: stroke }}
            >
              {formatCurrency(last)}
            </motion.p>
            <p className="text-[10px] text-muted">
              {formatPercent(pnlPct)} ({pnl >= 0 ? "+" : ""}{formatCurrency(pnl)})
            </p>
          </div>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={200}>
        <AreaChart data={data} margin={{ top: 5, right: 5, bottom: 5, left: 5 }}>
          <defs>
            <linearGradient id="equityGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={stroke} stopOpacity={0.3} />
              <stop offset="100%" stopColor={stroke} stopOpacity={0} />
            </linearGradient>
          </defs>
          <XAxis dataKey="ts" hide />
          <YAxis
            domain={["auto", "auto"]}
            width={50}
            tick={{ fill: "#7C89A0", fontSize: 10 }}
            tickFormatter={(v) => `$${v.toFixed(2)}`}
            axisLine={false}
            tickLine={false}
          />
          <ReferenceLine y={starting} stroke="rgba(124, 137, 160, 0.3)" strokeDasharray="3 3" />
          <Tooltip
            contentStyle={{
              background: "#1a2233",
              border: "1px solid rgba(40, 224, 200, 0.3)",
              borderRadius: "8px",
              fontSize: "12px",
            }}
            formatter={(value: number) => [formatCurrency(value), "Equity"]}
            labelStyle={{ color: "#7c89a0" }}
          />
          <Area
            type="monotone"
            dataKey="equity"
            stroke={stroke}
            fill="url(#equityGrad)"
            strokeWidth={2}
            dot={false}
            animationDuration={1000}
          />
        </AreaChart>
      </ResponsiveContainer>

      {/* Stats row */}
      <div className="grid grid-cols-4 gap-3 mt-3 pt-3 border-t border-white/5">
        <StatItem label="Starting" value={formatCurrency(starting)} />
        <StatItem label="Current" value={formatCurrency(last)} color={stroke} />
        <StatItem label="Max" value={formatCurrency(maxEquity)} />
        <StatItem label="Drawdown" value={`-${drawdown.toFixed(2)}%`} color={drawdown > 3 ? "#ff5c7a" : "#7c89a0"} />
      </div>
    </div>
  );
}

function StatItem({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div>
      <p className="text-[10px] text-muted uppercase tracking-wide">{label}</p>
      <p className="text-xs font-mono" style={{ color: color ?? "#e6ecf5" }}>{value}</p>
    </div>
  );
}
