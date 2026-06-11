"use client";

import { useEffect, useState } from "react";
import { fetchGlobalData } from "../lib/market-data";
import { formatCompact, formatPercent, cn } from "../lib/utils";
import { TrendingUp, TrendingDown, DollarSign, BarChart3 } from "lucide-react";

interface GlobalData {
  total_market_cap: number;
  total_volume: number;
  market_cap_change_percentage_24h: number;
  btc_dominance: number;
}

export function GlobalStats() {
  const [data, setData] = useState<GlobalData | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const d = await fetchGlobalData();
        setData(d);
      } catch (e) {
        console.error("Global stats error:", e);
      }
    }
    load();
    const id = setInterval(load, 60000);
    return () => clearInterval(id);
  }, []);

  if (!data) {
    return (
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="bg-panel border border-white/5 rounded-xl p-3 animate-pulse h-20" />
        ))}
      </div>
    );
  }

  const isUp = data.market_cap_change_percentage_24h >= 0;

  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
      <StatCard
        icon={<DollarSign size={14} className="text-teal" />}
        label="Total Market Cap"
        value={formatCompact(data.total_market_cap)}
        change={data.market_cap_change_percentage_24h}
      />
      <StatCard
        icon={<BarChart3 size={14} className="text-blue" />}
        label="24h Volume"
        value={formatCompact(data.total_volume)}
      />
      <StatCard
        icon={isUp ? <TrendingUp size={14} className="text-gain" /> : <TrendingDown size={14} className="text-loss" />}
        label="24h Change"
        value={formatPercent(data.market_cap_change_percentage_24h)}
        isPositive={isUp}
      />
      <StatCard
        icon={<div className="w-3.5 h-3.5 rounded-full bg-amber/30 flex items-center justify-center text-[8px] font-bold text-amber">₿</div>}
        label="BTC Dominance"
        value={`${data.btc_dominance.toFixed(1)}%`}
      />
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  change,
  isPositive,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  change?: number;
  isPositive?: boolean;
}) {
  return (
    <div className="bg-panel border border-white/5 rounded-xl p-3">
      <div className="flex items-center gap-2 mb-2">
        {icon}
        <span className="text-[10px] text-muted uppercase tracking-wide">{label}</span>
      </div>
      <p className={cn(
        "text-lg font-mono font-bold",
        isPositive === true && "text-gain",
        isPositive === false && "text-loss"
      )}>
        {value}
      </p>
      {change !== undefined && (
        <p className={cn("text-[10px] font-mono", change >= 0 ? "text-gain" : "text-loss")}>
          {formatPercent(change)} 24h
        </p>
      )}
    </div>
  );
}
