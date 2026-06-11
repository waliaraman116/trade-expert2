"use client";

import { useState, useRef } from "react";
import { motion } from "framer-motion";
import { AlertOctagon, ShieldAlert } from "lucide-react";
import { cn } from "../lib/utils";

export function KillSwitch() {
  const [holding, setHolding] = useState(false);
  const [progress, setProgress] = useState(0);
  const [activated, setActivated] = useState(false);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const startHold = () => {
    setHolding(true);
    let p = 0;
    intervalRef.current = setInterval(() => {
      p += 2;
      setProgress(p);
      if (p >= 100) {
        if (intervalRef.current) clearInterval(intervalRef.current);
        setActivated(true);
        setHolding(false);
      }
    }, 30);
  };

  const endHold = () => {
    if (intervalRef.current) clearInterval(intervalRef.current);
    setHolding(false);
    setProgress(0);
  };

  const reset = () => {
    setActivated(false);
    setProgress(0);
  };

  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <div className="flex items-center gap-2 mb-4">
        <ShieldAlert size={14} className="text-loss" />
        <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted">
          Emergency Kill Switch
        </h3>
      </div>

      {activated ? (
        <motion.div
          initial={{ opacity: 0, scale: 0.95 }}
          animate={{ opacity: 1, scale: 1 }}
          className="text-center py-4"
        >
          <AlertOctagon size={32} className="text-loss mx-auto mb-2 animate-pulse" />
          <p className="text-sm font-bold text-loss mb-1">TRADING HALTED</p>
          <p className="text-xs text-muted mb-4">
            All trading activity has been stopped. No new positions will be opened.
          </p>
          <button
            onClick={reset}
            className="text-xs px-4 py-2 border border-white/20 rounded-lg text-white/70 hover:text-white hover:border-white/40 transition-colors"
          >
            Resume Trading
          </button>
        </motion.div>
      ) : (
        <div className="text-center">
          <p className="text-xs text-muted mb-4">
            Hold to activate. Halts all trading and cancels pending orders.
          </p>

          {/* Kill switch button */}
          <div className="relative inline-block">
            <button
              onMouseDown={startHold}
              onMouseUp={endHold}
              onMouseLeave={endHold}
              onTouchStart={startHold}
              onTouchEnd={endHold}
              className={cn(
                "relative w-24 h-24 rounded-full border-4 flex items-center justify-center transition-all duration-200",
                holding
                  ? "border-loss bg-loss/20 scale-95"
                  : "border-loss/40 bg-loss/5 hover:border-loss/60 hover:bg-loss/10"
              )}
            >
              <AlertOctagon size={28} className={cn("text-loss", holding && "animate-pulse")} />

              {/* Progress ring */}
              {progress > 0 && (
                <svg className="absolute inset-0 -rotate-90" viewBox="0 0 100 100">
                  <circle
                    cx="50" cy="50" r="44"
                    fill="none"
                    stroke="#ff5c7a"
                    strokeWidth="4"
                    strokeDasharray={`${2 * Math.PI * 44}`}
                    strokeDashoffset={2 * Math.PI * 44 * (1 - progress / 100)}
                    strokeLinecap="round"
                  />
                </svg>
              )}
            </button>
          </div>

          <p className="text-[10px] text-muted mt-3">
            Scope: Account · Irreversible until manually resumed
          </p>
        </div>
      )}
    </div>
  );
}
