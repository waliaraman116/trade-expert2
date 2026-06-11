"use client";

import { useEffect, useState } from "react";
import { CryptoPrice, fetchCryptoPrices } from "../lib/market-data";
import { cn, formatPercent, formatCompact } from "../lib/utils";
import { motion } from "framer-motion";

export function MarketHeatmap() {
  const [coins, setCoins] = useState<CryptoPrice[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        const data = await fetchCryptoPrices(20);
        setCoins(data);
      } catch (e) {
        console.error("Heatmap fetch error:", e);
      } finally {
        setLoading(false);
      }
    }
    load();
    const id = setInterval(load, 30000); // Refresh every 30s
    return () => clearInterval(id);
  }, []);

  if (loading) {
    return (
      <div className="bg-panel border border-white/5 rounded-xl p-4">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted mb-3">
          Market Heatmap
        </h3>
        <div className="grid grid-cols-4 gap-2">
          {Array.from({ length: 12 }).map((_, i) => (
            <div key={i} className="h-16 rounded-lg bg-white/5 animate-pulse" />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted mb-3">
        Market Heatmap (24h Change)
      </h3>
      <div className="grid grid-cols-4 md:grid-cols-5 gap-1.5">
        {coins.map((coin, idx) => {
          const change = coin.price_change_percentage_24h;
          const isUp = change >= 0;
          const intensity = Math.min(Math.abs(change) / 10, 1);

          return (
            <motion.div
              key={coin.id}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: idx * 0.02 }}
              className={cn(
                "relative rounded-lg p-2 flex flex-col items-center justify-center cursor-pointer",
                "border border-white/5 hover:border-white/20 transition-all duration-200",
                "min-h-[60px]"
              )}
              style={{
                background: isUp
                  ? `rgba(31, 209, 142, ${0.05 + intensity * 0.2})`
                  : `rgba(255, 92, 122, ${0.05 + intensity * 0.2})`,
              }}
            >
              <span className="text-[10px] font-bold uppercase text-white/80">
                {coin.symbol}
              </span>
              <span
                className={cn(
                  "text-xs font-mono font-bold mt-0.5",
                  isUp ? "text-gain" : "text-loss"
                )}
              >
                {formatPercent(change)}
              </span>
              <span className="text-[9px] text-muted mt-0.5">
                {formatCompact(coin.market_cap)}
              </span>
            </motion.div>
          );
        })}
      </div>
    </div>
  );
}
