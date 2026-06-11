"use client";

import { useStore } from "../lib/store";
import { Bell, Zap, Wifi, WifiOff } from "lucide-react";
import { useEffect, useState } from "react";
import { cn } from "../lib/utils";

export function TopBar() {
  const { mode, regime, isHalted } = useStore();
  const [connected, setConnected] = useState(true);
  const [time, setTime] = useState("");

  useEffect(() => {
    const tick = () => {
      setTime(
        new Date().toLocaleTimeString("en-US", {
          hour12: false,
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        })
      );
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  // Simulate connection status
  useEffect(() => {
    const id = setInterval(() => setConnected(true), 5000);
    return () => clearInterval(id);
  }, []);

  return (
    <header className="h-14 bg-panel/80 backdrop-blur-md border-b border-white/5 flex items-center justify-between px-6 sticky top-0 z-50">
      <div className="flex items-center gap-4">
        <h2 className="text-sm font-medium text-white/90">
          AI Trading Platform
        </h2>
        <div className="h-4 w-px bg-white/10" />
        <span
          className={cn(
            "text-xs font-mono px-2 py-0.5 rounded",
            regime === "TRENDING_UP" && "bg-gain/15 text-gain",
            regime === "TRENDING_DOWN" && "bg-loss/15 text-loss",
            regime === "RANGING" && "bg-blue/15 text-blue",
            regime === "HIGH_VOLATILITY" && "bg-amber/15 text-amber",
            regime === "LOW_VOLATILITY" && "bg-muted/15 text-muted"
          )}
        >
          {regime.replace("_", " ")}
        </span>
      </div>

      <div className="flex items-center gap-4">
        {isHalted && (
          <span className="text-xs font-bold text-loss bg-loss/15 px-3 py-1 rounded-full animate-pulse">
            HALTED
          </span>
        )}

        {/* Connection status */}
        <div className="flex items-center gap-1.5">
          {connected ? (
            <Wifi size={14} className="text-gain" />
          ) : (
            <WifiOff size={14} className="text-loss" />
          )}
          <span className="text-xs text-muted">
            {connected ? "Live" : "Disconnected"}
          </span>
        </div>

        <div className="h-4 w-px bg-white/10" />

        {/* Time */}
        <span className="text-xs font-mono text-muted">{time} UTC</span>

        <div className="h-4 w-px bg-white/10" />

        {/* Notifications */}
        <button className="relative p-1.5 rounded-lg hover:bg-white/5 transition-colors">
          <Bell size={16} className="text-muted" />
          <span className="absolute -top-0.5 -right-0.5 w-2 h-2 bg-teal rounded-full" />
        </button>

        {/* Live indicator */}
        <div className="flex items-center gap-1.5">
          <Zap size={12} className="text-teal" />
          <span className="text-[10px] font-mono text-teal uppercase tracking-wider">
            {mode}
          </span>
        </div>
      </div>
    </header>
  );
}
