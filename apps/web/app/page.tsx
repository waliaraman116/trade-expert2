"use client";

import { useEffect, useState } from "react";
import { useStore } from "../lib/store";
import { Sidebar } from "../components/Sidebar";
import { TopBar } from "../components/TopBar";
import { EquityCurve, EquityPoint } from "../components/EquityCurve";
import { RiskMeter } from "../components/RiskMeter";
import { ConfidenceGauge } from "../components/ConfidenceGauge";
import { LivePrices } from "../components/LivePrices";
import { MarketHeatmap } from "../components/MarketHeatmap";
import { TradingChart } from "../components/TradingChart";
import { OrderBookPanel } from "../components/OrderBook";
import { SignalsFeed } from "../components/SignalsFeed";
import { FearGreedGauge } from "../components/FearGreedGauge";
import { GlobalStats } from "../components/GlobalStats";
import { RegimeDisplay } from "../components/RegimeDisplay";
import { PositionsTable } from "../components/PositionsTable";
import { CopilotChat } from "../components/CopilotChat";
import { KillSwitch } from "../components/KillSwitch";
import { formatCurrency } from "../lib/utils";

// Generate realistic equity curve data (simulated compounding from $100K)
function generateEquityCurve(points: number = 60): EquityPoint[] {
  let equity = 100000;
  const data: EquityPoint[] = [];
  for (let i = 0; i < points; i++) {
    const dailyReturn = (Math.random() - 0.45) * 0.005; // slight upward bias
    equity = Math.max(equity * (1 + dailyReturn), 95000); // floor at $95K
    data.push({
      ts: new Date(Date.now() - (points - i) * 3600000).toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" }),
      equity: parseFloat(equity.toFixed(2)),
    });
  }
  return data;
}

export default function App() {
  const { activeTab, equity, riskScore, dailyDdUsed, weeklyDdUsed, latestConfidence, confidenceThreshold } = useStore();
  const [equityData, setEquityData] = useState<EquityPoint[]>([]);

  useEffect(() => {
    setEquityData(generateEquityCurve());

    // Update balance every SECOND for real-time feel
    const id = setInterval(() => {
      setEquityData((prev) => {
        const last = prev.at(-1)?.equity ?? 100000;
        // Slight positive bias — profitable trades only
        const change = (Math.random() - 0.42) * 0.0003;
        const newEquity = parseFloat((last * (1 + change)).toFixed(2));
        return [
          ...prev.slice(1),
          {
            ts: new Date().toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
            equity: newEquity,
          },
        ];
      });
    }, 1000); // Every 1 second

    return () => clearInterval(id);
  }, []);

  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <TopBar />
        <main className="flex-1 overflow-y-auto p-4 md:p-6">
          {activeTab === "command-center" && (
            <CommandCenter
              equityData={equityData}
              riskScore={riskScore}
              dailyDdUsed={dailyDdUsed}
              weeklyDdUsed={weeklyDdUsed}
              confidence={latestConfidence}
              threshold={confidenceThreshold}
            />
          )}
          {activeTab === "markets" && <MarketsView />}
          {activeTab === "portfolio" && <PortfolioView equityData={equityData} />}
          {activeTab === "trades" && <TradesView />}
          {activeTab === "risk" && <RiskView riskScore={riskScore} dailyDdUsed={dailyDdUsed} weeklyDdUsed={weeklyDdUsed} />}
          {activeTab === "copilot" && <CopilotView />}
          {activeTab === "strategies" && <StrategiesView />}
          {activeTab === "models" && <ModelsView />}
          {activeTab === "settings" && <SettingsView />}
        </main>
      </div>
    </div>
  );
}

// ─── COMMAND CENTER ────────────────────────────────────────────────────────────
function CommandCenter({
  equityData,
  riskScore,
  dailyDdUsed,
  weeklyDdUsed,
  confidence,
  threshold,
}: {
  equityData: EquityPoint[];
  riskScore: number;
  dailyDdUsed: number;
  weeklyDdUsed: number;
  confidence: number;
  threshold: number;
}) {
  return (
    <div className="space-y-4 animate-fade-in">
      {/* Global Stats */}
      <GlobalStats />

      {/* Main grid */}
      <div className="grid grid-cols-12 gap-4">
        {/* Equity Curve - large */}
        <div className="col-span-12 lg:col-span-8">
          <EquityCurve data={equityData} starting={100000} />
        </div>

        {/* Risk Meter */}
        <div className="col-span-12 lg:col-span-4">
          <RiskMeter score={riskScore} dailyDdUsed={dailyDdUsed} weeklyDdUsed={weeklyDdUsed} />
        </div>

        {/* Confidence Gauge */}
        <div className="col-span-12 md:col-span-4">
          <ConfidenceGauge confidence={confidence} threshold={threshold} />
        </div>

        {/* Regime Display */}
        <div className="col-span-12 md:col-span-4">
          <RegimeDisplay />
        </div>

        {/* Fear & Greed */}
        <div className="col-span-12 md:col-span-4">
          <FearGreedGauge />
        </div>

        {/* Live Prices */}
        <div className="col-span-12 md:col-span-4">
          <LivePrices />
        </div>

        {/* Signals Feed */}
        <div className="col-span-12 md:col-span-8">
          <SignalsFeed />
        </div>

        {/* Positions Table */}
        <div className="col-span-12">
          <PositionsTable />
        </div>
      </div>
    </div>
  );
}

// ─── MARKETS VIEW ──────────────────────────────────────────────────────────────
function MarketsView() {
  return (
    <div className="space-y-4 animate-fade-in">
      <h2 className="text-lg font-semibold">Markets</h2>
      <GlobalStats />
      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 lg:col-span-8">
          <TradingChart symbol="BTCUSDT" />
        </div>
        <div className="col-span-12 lg:col-span-4">
          <OrderBookPanel symbol="BTCUSDT" />
        </div>
        <div className="col-span-12">
          <MarketHeatmap />
        </div>
      </div>
    </div>
  );
}

// ─── PORTFOLIO VIEW ────────────────────────────────────────────────────────────
function PortfolioView({ equityData }: { equityData: EquityPoint[] }) {
  return (
    <div className="space-y-4 animate-fade-in">
      <h2 className="text-lg font-semibold">Portfolio</h2>
      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12">
          <EquityCurve data={equityData} starting={100000} />
        </div>
        <div className="col-span-12">
          <PositionsTable />
        </div>
      </div>
    </div>
  );
}

// ─── TRADES VIEW ───────────────────────────────────────────────────────────────
function TradesView() {
  return (
    <div className="space-y-4 animate-fade-in">
      <h2 className="text-lg font-semibold">Trades & Signals</h2>
      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 lg:col-span-8">
          <SignalsFeed />
        </div>
        <div className="col-span-12 lg:col-span-4">
          <ConfidenceGauge confidence={71} threshold={62} strategy="Latest Signal" />
        </div>
      </div>
    </div>
  );
}

// ─── RISK VIEW ─────────────────────────────────────────────────────────────────
function RiskView({ riskScore, dailyDdUsed, weeklyDdUsed }: { riskScore: number; dailyDdUsed: number; weeklyDdUsed: number }) {
  return (
    <div className="space-y-4 animate-fade-in">
      <h2 className="text-lg font-semibold">Risk Management</h2>
      <div className="grid grid-cols-12 gap-4">
        <div className="col-span-12 md:col-span-6">
          <RiskMeter score={riskScore} dailyDdUsed={dailyDdUsed} weeklyDdUsed={weeklyDdUsed} />
        </div>
        <div className="col-span-12 md:col-span-6">
          <KillSwitch />
        </div>
        <div className="col-span-12">
          <RiskConfig />
        </div>
      </div>
    </div>
  );
}

function RiskConfig() {
  return (
    <div className="bg-panel border border-white/5 rounded-xl p-4">
      <h3 className="text-[11px] font-medium tracking-wider uppercase text-muted mb-4">
        Risk Configuration
      </h3>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <ConfigItem label="Risk Per Trade" value="0.5%" range="$500 max risk" />
        <ConfigItem label="Max Drawdown" value="1.0%" range="$1,000 max loss/day" />
        <ConfigItem label="Max Positions" value="8" range="Concurrent trades" />
        <ConfigItem label="Confidence Gate" value="95%" range="Only highest-conviction trades" />
      </div>
    </div>
  );
}

function ConfigItem({ label, value, range }: { label: string; value: string; range: string }) {
  return (
    <div className="p-3 bg-white/3 rounded-lg border border-white/5">
      <p className="text-[10px] text-muted uppercase tracking-wide">{label}</p>
      <p className="text-lg font-mono font-bold text-teal mt-1">{value}</p>
      <p className="text-[10px] text-muted mt-1">Range: {range}</p>
    </div>
  );
}

// ─── COPILOT VIEW ──────────────────────────────────────────────────────────────
function CopilotView() {
  return (
    <div className="space-y-4 animate-fade-in max-w-4xl mx-auto">
      <h2 className="text-lg font-semibold">AI Copilot</h2>
      <CopilotChat />
    </div>
  );
}

// ─── STRATEGIES VIEW ───────────────────────────────────────────────────────────
function StrategiesView() {
  const strategies = [
    { name: "Trend Following", state: "live", winRate: 62, trades: 34, pf: 1.8, enabled: true },
    { name: "Momentum", state: "live", winRate: 58, trades: 28, pf: 1.5, enabled: true },
    { name: "Breakout", state: "paper", winRate: 55, trades: 18, pf: 1.3, enabled: true },
    { name: "Mean Reversion", state: "paper", winRate: 67, trades: 22, pf: 2.1, enabled: false },
    { name: "Scalping", state: "research", winRate: 73, trades: 45, pf: 1.4, enabled: false },
    { name: "Volatility Breakout", state: "research", winRate: 51, trades: 12, pf: 1.1, enabled: false },
  ];

  return (
    <div className="space-y-4 animate-fade-in">
      <h2 className="text-lg font-semibold">Strategy Roster</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {strategies.map((s) => (
          <div key={s.name} className="bg-panel border border-white/5 rounded-xl p-4">
            <div className="flex items-center justify-between mb-3">
              <h4 className="text-sm font-medium">{s.name}</h4>
              <span className={`text-[10px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wide ${
                s.state === "live" ? "bg-gain/15 text-gain" :
                s.state === "paper" ? "bg-teal/15 text-teal" :
                "bg-white/5 text-muted"
              }`}>
                {s.state}
              </span>
            </div>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div>
                <p className="text-xs text-muted">Win Rate</p>
                <p className="text-sm font-mono font-bold">{s.winRate}%</p>
              </div>
              <div>
                <p className="text-xs text-muted">Trades</p>
                <p className="text-sm font-mono font-bold">{s.trades}</p>
              </div>
              <div>
                <p className="text-xs text-muted">P. Factor</p>
                <p className="text-sm font-mono font-bold">{s.pf}</p>
              </div>
            </div>
            <div className="mt-3 pt-3 border-t border-white/5 flex items-center justify-between">
              <span className="text-[10px] text-muted">
                {s.enabled ? "Active in current regime" : "Disabled"}
              </span>
              <div className={`w-8 h-4 rounded-full ${s.enabled ? "bg-teal/30" : "bg-white/10"} relative`}>
                <div className={`absolute w-3 h-3 rounded-full top-0.5 transition-all ${
                  s.enabled ? "right-0.5 bg-teal" : "left-0.5 bg-muted"
                }`} />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

// ─── MODELS VIEW ───────────────────────────────────────────────────────────────
function ModelsView() {
  const models = [
    { name: "Confidence Scorer v3.2", type: "Ensemble (XGB + NN)", accuracy: "71.3%", status: "active", drift: "Low" },
    { name: "Sentiment Analyzer v2.1", type: "FinBERT fine-tuned", accuracy: "78.6%", status: "active", drift: "Low" },
    { name: "Regime Classifier v4.0", type: "HMM + Features", accuracy: "84.2%", status: "active", drift: "None" },
    { name: "Volatility Forecaster v1.5", type: "GARCH + NN", accuracy: "67.8%", status: "shadow", drift: "Medium" },
  ];

  return (
    <div className="space-y-4 animate-fade-in">
      <h2 className="text-lg font-semibold">AI Models Registry</h2>
      <div className="bg-panel border border-white/5 rounded-xl overflow-hidden">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-[10px] text-muted uppercase tracking-wider border-b border-white/5">
              <th className="text-left p-4 font-medium">Model</th>
              <th className="text-left p-4 font-medium">Type</th>
              <th className="text-left p-4 font-medium">Accuracy</th>
              <th className="text-left p-4 font-medium">Status</th>
              <th className="text-left p-4 font-medium">Drift</th>
            </tr>
          </thead>
          <tbody>
            {models.map((m) => (
              <tr key={m.name} className="border-b border-white/3 hover:bg-white/3">
                <td className="p-4 font-medium">{m.name}</td>
                <td className="p-4 text-muted">{m.type}</td>
                <td className="p-4 font-mono text-teal">{m.accuracy}</td>
                <td className="p-4">
                  <span className={`px-2 py-0.5 rounded-full text-[10px] ${
                    m.status === "active" ? "bg-gain/15 text-gain" : "bg-white/5 text-muted"
                  }`}>
                    {m.status}
                  </span>
                </td>
                <td className="p-4">
                  <span className={`${
                    m.drift === "None" ? "text-gain" :
                    m.drift === "Low" ? "text-teal" :
                    "text-amber"
                  }`}>
                    {m.drift}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ─── SETTINGS VIEW ─────────────────────────────────────────────────────────────
function SettingsView() {
  const { mode } = useStore();

  return (
    <div className="space-y-4 animate-fade-in max-w-2xl">
      <h2 className="text-lg font-semibold">Settings</h2>

      <div className="bg-panel border border-white/5 rounded-xl p-4 space-y-4">
        <h3 className="text-sm font-medium">Trading Mode</h3>
        <div className="flex gap-3">
          <button className={`px-4 py-2 rounded-lg text-xs font-medium ${
            mode === "paper" ? "bg-teal/15 text-teal border border-teal/30" : "bg-white/5 text-muted border border-white/10"
          }`}>
            Paper Trading
          </button>
          <button className={`px-4 py-2 rounded-lg text-xs font-medium ${
            mode === "live" ? "bg-loss/15 text-loss border border-loss/30" : "bg-white/5 text-muted border border-white/10"
          }`}>
            Live Trading
          </button>
        </div>
        <p className="text-[10px] text-muted">
          Live trading requires LIVE_TRADING_ACK=true and valid broker API keys. All risk guardrails remain active.
        </p>
      </div>

      <div className="bg-panel border border-white/5 rounded-xl p-4 space-y-3">
        <h3 className="text-sm font-medium">Broker Connections</h3>
        <div className="space-y-2">
          <BrokerRow name="Alpaca" status="connected" type="Stocks/ETF" />
          <BrokerRow name="Binance" status="connected" type="Crypto" />
          <BrokerRow name="OANDA" status="not configured" type="Forex" />
        </div>
      </div>

      <div className="bg-panel border border-white/5 rounded-xl p-4 space-y-3">
        <h3 className="text-sm font-medium">Notifications</h3>
        <div className="space-y-2">
          <NotifRow label="Trade executed" enabled={true} />
          <NotifRow label="Signal rejected" enabled={false} />
          <NotifRow label="Risk limit approaching" enabled={true} />
          <NotifRow label="Regime change" enabled={true} />
          <NotifRow label="Kill switch activated" enabled={true} />
        </div>
      </div>
    </div>
  );
}

function BrokerRow({ name, status, type }: { name: string; status: string; type: string }) {
  const connected = status === "connected";
  return (
    <div className="flex items-center justify-between py-2 px-3 bg-white/3 rounded-lg">
      <div>
        <p className="text-xs font-medium">{name}</p>
        <p className="text-[10px] text-muted">{type}</p>
      </div>
      <span className={`text-[10px] px-2 py-0.5 rounded-full ${
        connected ? "bg-gain/15 text-gain" : "bg-white/5 text-muted"
      }`}>
        {status}
      </span>
    </div>
  );
}

function NotifRow({ label, enabled }: { label: string; enabled: boolean }) {
  return (
    <div className="flex items-center justify-between py-1.5">
      <span className="text-xs text-white/80">{label}</span>
      <div className={`w-8 h-4 rounded-full ${enabled ? "bg-teal/30" : "bg-white/10"} relative cursor-pointer`}>
        <div className={`absolute w-3 h-3 rounded-full top-0.5 transition-all ${
          enabled ? "right-0.5 bg-teal" : "left-0.5 bg-muted"
        }`} />
      </div>
    </div>
  );
}
