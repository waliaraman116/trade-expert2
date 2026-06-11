"use client";

import { useEffect, useRef, useState } from "react";
import { fetchKlines, OHLCVCandle } from "../lib/market-data";
import { createChart, ColorType } from "lightweight-charts";
import type { IChartApi, ISeriesApi, CandlestickData, HistogramData, Time } from "lightweight-charts";

interface TradingChartProps {
  symbol?: string;
  interval?: string;
}

const INTERVALS = ["1m", "5m", "15m", "1h", "4h", "1d"];

export function TradingChart({ symbol = "BTCUSDT", interval: defaultInterval = "1h" }: TradingChartProps) {
  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [activeInterval, setActiveInterval] = useState(defaultInterval);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!chartContainerRef.current) return;

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: "#121823" },
        textColor: "#7c89a0",
      },
      grid: {
        vertLines: { color: "rgba(124, 137, 160, 0.06)" },
        horzLines: { color: "rgba(124, 137, 160, 0.06)" },
      },
      width: chartContainerRef.current.clientWidth,
      height: 350,
      crosshair: {
        vertLine: { color: "rgba(40, 224, 200, 0.3)", labelBackgroundColor: "#28e0c8" },
        horzLine: { color: "rgba(40, 224, 200, 0.3)", labelBackgroundColor: "#28e0c8" },
      },
      timeScale: {
        borderColor: "rgba(124, 137, 160, 0.1)",
        timeVisible: true,
      },
      rightPriceScale: {
        borderColor: "rgba(124, 137, 160, 0.1)",
      },
    });

    chartRef.current = chart;

    // Use the v5 API
    const candleSeries = chart.addSeries({
      type: "Candlestick",
      upColor: "#1fd18e",
      downColor: "#ff5c7a",
      borderUpColor: "#1fd18e",
      borderDownColor: "#ff5c7a",
      wickUpColor: "#1fd18e",
      wickDownColor: "#ff5c7a",
    } as any);

    const volumeSeries = chart.addSeries({
      type: "Histogram",
      color: "#3d7bff",
      priceFormat: { type: "volume" },
      priceScaleId: "",
    } as any);

    volumeSeries.priceScale().applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });

    async function loadData() {
      setLoading(true);
      setError(null);
      try {
        const candles = await fetchKlines(symbol, activeInterval, 200);
        const candleData = candles.map((c) => ({
          time: c.time as Time,
          open: c.open,
          high: c.high,
          low: c.low,
          close: c.close,
        }));
        const volumeData = candles.map((c) => ({
          time: c.time as Time,
          value: c.volume,
          color: c.close >= c.open ? "rgba(31, 209, 142, 0.3)" : "rgba(255, 92, 122, 0.3)",
        }));

        candleSeries.setData(candleData);
        volumeSeries.setData(volumeData);
        chart.timeScale().fitContent();
      } catch (e: any) {
        setError(e.message);
      } finally {
        setLoading(false);
      }
    }

    loadData();

    const handleResize = () => {
      if (chartContainerRef.current) {
        chart.applyOptions({ width: chartContainerRef.current.clientWidth });
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
    };
  }, [symbol, activeInterval]);

  return (
    <div className="bg-panel border border-white/5 rounded-xl overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 border-b border-white/5">
        <div className="flex items-center gap-3">
          <h3 className="text-sm font-semibold">{symbol}</h3>
          <span className="text-xs text-muted">Real-time Candlestick</span>
        </div>
        <div className="flex items-center gap-1">
          {INTERVALS.map((tf) => (
            <button
              key={tf}
              onClick={() => setActiveInterval(tf)}
              className={`px-2 py-1 text-[10px] font-mono rounded transition-colors ${
                activeInterval === tf
                  ? "bg-teal/15 text-teal"
                  : "text-muted hover:text-white hover:bg-white/5"
              }`}
            >
              {tf}
            </button>
          ))}
        </div>
      </div>

      <div className="relative">
        {loading && (
          <div className="absolute inset-0 flex items-center justify-center bg-panel/80 z-10">
            <div className="text-sm text-muted">Loading chart data...</div>
          </div>
        )}
        {error && (
          <div className="absolute inset-0 flex items-center justify-center bg-panel/80 z-10">
            <div className="text-sm text-loss">{error}</div>
          </div>
        )}
        <div ref={chartContainerRef} />
      </div>
    </div>
  );
}
