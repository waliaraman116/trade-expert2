"use client";

import { motion } from "framer-motion";
import { Brain } from "lucide-react";

interface ConfidenceGaugeProps {
  confidence: number;
  threshold: number;
  strategy?: string;
}

export function ConfidenceGauge({ confidence, threshold, strategy = "Ensemble" }: ConfidenceGaugeProps) {
  const pass = confidence >= threshold;

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          AI Confidence
        </h3>
        <Brain size={14} className={pass ? "text-teal" : "text-muted"} />
      </div>

      {/* Circular gauge */}
      <div className="flex items-center gap-4">
        <div className="relative w-20 h-20">
          <svg className="w-full h-full -rotate-90" viewBox="0 0 100 100">
            {/* Background circle */}
            <circle
              cx="50" cy="50" r="40"
              fill="none"
              stroke="rgba(255,255,255,0.05)"
              strokeWidth="8"
            />
            {/* Progress circle */}
            <motion.circle
              cx="50" cy="50" r="40"
              fill="none"
              stroke={pass ? "#28e0c8" : "#7c89a0"}
              strokeWidth="8"
              strokeLinecap="round"
              initial={{ strokeDasharray: "251.2", strokeDashoffset: "251.2" }}
              animate={{ strokeDashoffset: 251.2 - (251.2 * confidence) / 100 }}
              transition={{ duration: 1, ease: "easeOut" }}
            />
            {/* Threshold marker */}
            <circle
              cx="50" cy="50" r="40"
              fill="none"
              stroke="#3d7bff"
              strokeWidth="8"
              strokeDasharray={`2 ${251.2 - 2}`}
              strokeDashoffset={251.2 - (251.2 * threshold) / 100}
              opacity={0.8}
            />
          </svg>
          <div className="absolute inset-0 flex items-center justify-center">
            <motion.span
              key={confidence}
              initial={{ opacity: 0.5, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              className="text-lg font-bold font-mono"
              style={{ color: pass ? "#28e0c8" : "#7c89a0" }}
            >
              {confidence}
            </motion.span>
          </div>
        </div>

        <div className="flex-1 space-y-2">
          <div>
            <p className="text-xs text-muted">Strategy</p>
            <p className="text-sm font-medium">{strategy}</p>
          </div>
          <div>
            <p className="text-xs text-muted">Threshold</p>
            <p className="text-sm font-mono text-blue">{threshold}%</p>
          </div>
          <div className={`text-xs font-medium px-2 py-0.5 rounded-full inline-block ${
            pass ? "bg-teal/15 text-teal" : "bg-white/5 text-muted"
          }`}>
            {pass ? "✓ Signal eligible" : "✗ Below threshold"}
          </div>
        </div>
      </div>
    </div>
  );
}
