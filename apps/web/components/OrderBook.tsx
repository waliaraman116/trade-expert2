"use client";

import { useEffect, useState } from "react";
import { fetchOrderBook, OrderBook as OrderBookType } from "../lib/market-data";
import { formatNumber } from "../lib/utils";

interface OrderBookProps {
  symbol?: string;
}

export function OrderBookPanel({ symbol = "BTCUSDT" }: OrderBookProps) {
  const [orderBook, setOrderBook] = useState<OrderBookType | null>(null);

  useEffect(() => {
    async function load() {
      try {
        const data = await fetchOrderBook(symbol, 15);
        setOrderBook(data);
      } catch (e) {
        console.error("Order book fetch error:", e);
      }
    }
    load();
    const id = setInterval(load, 2000); // Refresh every 2s
    return () => clearInterval(id);
  }, [symbol]);

  if (!orderBook) {
    return (
      <div className="bg-panel border border-white/5 rounded-xl p-4">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted mb-3">
          Order Book
        </h3>
        <div className="animate-pulse space-y-1">
          {Array.from({ length: 10 }).map((_, i) => (
            <div key={i} className="h-5 bg-white/5 rounded" />
          ))}
        </div>
      </div>
    );
  }

  const maxQty = Math.max(
    ...orderBook.bids.map((b) => b.qty),
    ...orderBook.asks.map((a) => a.qty)
  );

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Order Book
        </h3>
        <span className="text-[10px] text-muted font-mono">{symbol}</span>
      </div>

      {/* Header */}
      <div className="grid grid-cols-3 text-[10px] text-muted uppercase tracking-wide mb-1 px-1">
        <span>Price</span>
        <span className="text-right">Amount</span>
        <span className="text-right">Total</span>
      </div>

      {/* Asks (reversed so lowest ask is at bottom) */}
      <div className="space-y-px mb-2">
        {[...orderBook.asks].reverse().slice(0, 10).map((ask, i) => (
          <div key={`ask-${i}`} className="relative grid grid-cols-3 text-xs py-0.5 px-1">
            <div
              className="absolute right-0 top-0 bottom-0 bg-loss/8"
              style={{ width: `${(ask.qty / maxQty) * 100}%` }}
            />
            <span className="font-mono text-loss relative z-10">
              {formatNumber(ask.price, 2)}
            </span>
            <span className="font-mono text-right text-white/70 relative z-10">
              {formatNumber(ask.qty, 5)}
            </span>
            <span className="font-mono text-right text-muted relative z-10">
              {formatNumber(ask.price * ask.qty, 0)}
            </span>
          </div>
        ))}
      </div>

      {/* Spread */}
      <div className="text-center py-1.5 border-y border-white/5">
        <span className="text-xs font-mono text-teal">
          Spread: {formatNumber(orderBook.asks[0]?.price - orderBook.bids[0]?.price, 2)}
        </span>
      </div>

      {/* Bids */}
      <div className="space-y-px mt-2">
        {orderBook.bids.slice(0, 10).map((bid, i) => (
          <div key={`bid-${i}`} className="relative grid grid-cols-3 text-xs py-0.5 px-1">
            <div
              className="absolute left-0 top-0 bottom-0 bg-gain/8"
              style={{ width: `${(bid.qty / maxQty) * 100}%` }}
            />
            <span className="font-mono text-gain relative z-10">
              {formatNumber(bid.price, 2)}
            </span>
            <span className="font-mono text-right text-white/70 relative z-10">
              {formatNumber(bid.qty, 5)}
            </span>
            <span className="font-mono text-right text-muted relative z-10">
              {formatNumber(bid.price * bid.qty, 0)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
