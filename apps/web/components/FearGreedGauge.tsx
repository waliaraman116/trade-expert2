"use client";

import { useEffect, useState } from "react";
import { fetchFearGreed } from "../lib/market-data";
import { motion } from "framer-motion";

export function FearGreedGauge() {
  const [value, setValue] = useState<number | null>(null);
  const [classification, setClassification] = useState("");

  useEffect(() => {
    async function load() {
      try {
        const data = await fetchFearGreed();
        setValue(data.value);
        setClassification(data.classification);
      } catch (e) {
        console.error("Fear/Greed fetch error:", e);
      }
    }
    load();
    const id = setInterval(load, 60000);
    return () => clearInterval(id);
  }, []);

  const getColor = (v: number) => {
    if (v <= 25) return "#ff5c7a";       // Extreme Fear
    if (v <= 45) return "#f5a623";       // Fear
    if (v <= 55) return "#7c89a0";       // Neutral
    if (v <= 75) return "#28e0c8";       // Greed
    return "#1fd18e";                     // Extreme Greed
  };

  const color = value !== null ? getColor(value) : "#7c89a0";

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted mb-3">
        Fear & Greed Index
      </h3>

      {value === null ? (
        <div className="flex items-center justify-center h-20 animate-pulse">
          <span className="text-sm text-muted">Loading...</span>
        </div>
      ) : (
        <div className="flex items-center gap-4">
          {/* Semicircular gauge */}
          <div className="relative w-24 h-14">
            <svg className="w-full h-full" viewBox="0 0 120 70">
              {/* Background arc */}
              <path
                d="M 10 60 A 50 50 0 0 1 110 60"
                fill="none"
                stroke="rgba(255,255,255,0.05)"
                strokeWidth="10"
                strokeLinecap="round"
              />
              {/* Value arc */}
              <motion.path
                d="M 10 60 A 50 50 0 0 1 110 60"
                fill="none"
                stroke={color}
                strokeWidth="10"
                strokeLinecap="round"
                initial={{ pathLength: 0 }}
                animate={{ pathLength: value / 100 }}
                transition={{ duration: 1, ease: "easeOut" }}
              />
              {/* Needle */}
              <motion.line
                x1="60"
                y1="60"
                x2="60"
                y2="20"
                stroke={color}
                strokeWidth="2"
                strokeLinecap="round"
                initial={{ rotate: -90 }}
                animate={{ rotate: -90 + (value / 100) * 180 }}
                style={{ transformOrigin: "60px 60px" }}
                transition={{ duration: 1, ease: "easeOut" }}
              />
            </svg>
          </div>

          <div>
            <motion.p
              key={value}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="text-2xl font-bold font-mono"
              style={{ color }}
            >
              {value}
            </motion.p>
            <p className="text-xs text-muted capitalize">{classification}</p>
          </div>
        </div>
      )}
    </div>
  );
}
