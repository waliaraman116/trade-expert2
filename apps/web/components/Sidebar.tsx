"use client";

import { useStore } from "../lib/store";
import {
  LayoutDashboard,
  Briefcase,
  History,
  Layers,
  Globe,
  Shield,
  Brain,
  MessageSquare,
  Settings,
  ChevronLeft,
  ChevronRight,
  Activity,
} from "lucide-react";
import { cn } from "../lib/utils";

const NAV_ITEMS = [
  { id: "command-center", label: "Command Center", icon: LayoutDashboard },
  { id: "portfolio", label: "Portfolio", icon: Briefcase },
  { id: "trades", label: "Trades & Signals", icon: History },
  { id: "strategies", label: "Strategies", icon: Layers },
  { id: "markets", label: "Markets", icon: Globe },
  { id: "risk", label: "Risk", icon: Shield },
  { id: "models", label: "AI Models", icon: Brain },
  { id: "copilot", label: "Copilot", icon: MessageSquare },
  { id: "settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const { activeTab, setActiveTab, sidebarOpen, toggleSidebar, mode } = useStore();

  return (
    <aside
      className={cn(
        "h-screen sticky top-0 flex flex-col bg-panel border-r border-white/5 transition-all duration-300",
        sidebarOpen ? "w-56" : "w-16"
      )}
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 h-16 border-b border-white/5">
        <Activity className="w-6 h-6 text-teal shrink-0" />
        {sidebarOpen && (
          <span className="font-semibold text-sm tracking-wide">TradeXpert</span>
        )}
      </div>

      {/* Mode badge */}
      <div className="px-4 py-3">
        <div
          className={cn(
            "px-3 py-1.5 rounded-full text-center text-[10px] font-bold tracking-widest uppercase",
            mode === "paper"
              ? "bg-teal/15 text-teal"
              : "bg-loss/20 text-loss"
          )}
        >
          {sidebarOpen ? (mode === "paper" ? "PAPER MODE" : "LIVE MODE") : mode[0].toUpperCase()}
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 py-2 space-y-0.5 overflow-y-auto">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={cn(
                "w-full flex items-center gap-3 px-4 py-2.5 text-sm transition-all duration-150",
                "hover:bg-white/5",
                active
                  ? "text-teal bg-teal/8 border-r-2 border-teal"
                  : "text-muted"
              )}
              title={item.label}
            >
              <Icon className="w-4.5 h-4.5 shrink-0" size={18} />
              {sidebarOpen && <span>{item.label}</span>}
            </button>
          );
        })}
      </nav>

      {/* Collapse toggle */}
      <button
        onClick={toggleSidebar}
        className="flex items-center justify-center h-12 border-t border-white/5 text-muted hover:text-white transition-colors"
      >
        {sidebarOpen ? <ChevronLeft size={18} /> : <ChevronRight size={18} />}
      </button>
    </aside>
  );
}
