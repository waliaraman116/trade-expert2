"use client";

import { useEffect, useState, useRef } from "react";
import { createBinanceWS } from "../lib/market-data";
import { formatCurrency, formatPercent, cn } from "../lib/utils";
import { TrendingUp, TrendingDown } from "lucide-react";

interface LivePrice {
  symbol: string;
  price: number;
  prevPrice: number;
  change24h: number;
}

const TRACKED_SYMBOLS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "SOLUSDT", "XRPUSDT"];

const SYMBOL_LABELS: Record<string, string> = {
  BTCUSDT: "BTC",
  ETHUSDT: "ETH",
  BNBUSDT: "BNB",
  SOLUSDT: "SOL",
  XRPUSDT: "XRP",
};

export function LivePrices() {
  const [prices, setPrices] = useState<Record<string, LivePrice>>({});
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    // Fetch initial 24hr data
    async function fetchInitial() {
      try {
        const res = await fetch(
          `https://api.binance.com/api/v3/ticker/24hr?symbols=${JSON.stringify(TRACKED_SYMBOLS)}`
        );
        const data = await res.json();
        const initial: Record<string, LivePrice> = {};
        data.forEach((t: any) => {
          initial[t.symbol] = {
            symbol: t.symbol,
            price: parseFloat(t.lastPrice),
            prevPrice: parseFloat(t.lastPrice),
            change24h: parseFloat(t.priceChangePercent),
          };
        });
        setPrices(initial);
      } catch (e) {
        console.error("Failed to fetch initial prices:", e);
      }
    }

    fetchInitial();

    // Connect WebSocket for live updates
    wsRef.current = createBinanceWS(TRACKED_SYMBOLS, (data) => {
      setPrices((prev) => ({
        ...prev,
        [data.symbol]: {
          symbol: data.symbol,
          price: data.price,
          prevPrice: prev[data.symbol]?.price ?? data.price,
          change24h: prev[data.symbol]?.change24h ?? 0,
        },
      }));
    });

    return () => {
      wsRef.current?.close();
    };
  }, []);

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted mb-3">
        Live Prices
      </h3>
      <div className="space-y-2">
        {TRACKED_SYMBOLS.map((sym) => {
          const data = prices[sym];
          if (!data) return (
            <div key={sym} className="flex justify-between items-center py-1.5 animate-pulse">
              <span className="text-sm text-white/60">{SYMBOL_LABELS[sym]}</span>
              <span className="text-xs text-muted">Loading...</span>
            </div>
          );

          const up = data.price >= data.prevPrice;
          const change24hUp = data.change24h >= 0;

          return (
            <div
              key={sym}
              className="flex justify-between items-center py-1.5 border-b border-white/3 last:border-0"
            >
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium">{SYMBOL_LABELS[sym]}</span>
              </div>
              <div className="flex items-center gap-3">
                <span
                  className={cn(
                    "text-sm font-mono transition-colors duration-200",
                    up ? "text-gain" : "text-loss"
                  )}
                >
                  {formatCurrency(data.price, data.price < 1 ? 4 : 2)}
                </span>
                <span
                  className={cn(
                    "text-xs font-mono flex items-center gap-0.5",
                    change24hUp ? "text-gain" : "text-loss"
                  )}
                >
                  {change24hUp ? <TrendingUp size={10} /> : <TrendingDown size={10} />}
                  {formatPercent(data.change24h)}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
