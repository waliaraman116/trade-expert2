"use client";

import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Send, Bot, User, Sparkles } from "lucide-react";
import { cn } from "../lib/utils";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  timestamp: number;
}

const SUGGESTIONS = [
  "Explain the current market regime",
  "What's the risk status right now?",
  "Analyze BTC momentum signals",
  "Suggest strategy adjustments",
  "Forecast next 24h scenarios",
];

// Simulated AI responses based on context
const AI_RESPONSES: Record<string, string> = {
  regime: `**Current Regime: TRENDING UP**\n\nBased on my analysis of 12 technical indicators across multiple timeframes:\n\n• **Trend strength:** Strong (ADX: 32.4, rising)\n• **Key drivers:** Bitcoin above 20/50 EMA, volume confirming, funding rates moderate\n• **Probability distribution:** 65% trending up, 20% ranging, 15% high volatility\n\n**Active strategies:** Trend Following, Momentum, Breakout\n**Disabled:** Mean Reversion (underperforms in directional markets)\n\n*Note: Regime detection uses an ensemble of EMA alignment, ADX, volatility percentile, and correlation regime models. Last calibrated: 2h ago.*`,
  
  risk: `**Risk Status: HEALTHY (Score: 22/100)**\n\n• Daily drawdown used: 0.8% / 3.0% limit\n• Weekly drawdown used: 0.3% / 7.0% limit\n• Consecutive losses: 0\n• Capital preservation: OFF\n• Kill switch: INACTIVE\n\n**Exposure breakdown:**\n- Crypto: $7.82 (78.2%)\n- Cash: $2.18 (21.8%)\n- Correlation bucket: Low risk (positions uncorrelated)\n\n**Assessment:** All guardrails are well within limits. Current risk budget allows 4-5 additional positions at 0.5% risk each before approaching daily limits.`,
  
  btc: `**BTC Momentum Analysis**\n\n**Timeframe confluence:**\n• 1H: Bullish momentum (RSI 62, MACD positive, above VWAP)\n• 4H: Neutral-bullish (consolidating above 20 EMA)\n• 1D: Strong uptrend (above all major MAs)\n\n**Latest signal:** BUY @ $104,250\n• Confidence: 71% (above 62% threshold)\n• Strategy: Trend Following\n• Entry reason: EMA alignment + volume thrust + RSI reset from oversold\n• Risk: 0.5% ($0.05)\n• Stop: $103,500 (below structure)\n• Target: $107,000 (2:1 R:R)\n\n**SHAP contributions:** Price action (+0.23), Volume (+0.18), Trend alignment (+0.15), Sentiment (+0.08), On-chain neutral (+0.02)`,
  
  strategy: `**Strategy Adjustment Recommendations**\n\nBased on the last 48h of performance data:\n\n1. **Mean Reversion** — Consider raising confidence threshold from 62% to 68%\n   - Reason: 2 of 3 recent signals were stopped out in trending conditions\n   - Expected improvement: +15% win rate in current regime\n\n2. **Scalping** — Performance is strong, no changes recommended\n   - Win rate: 73% (last 20 trades)\n   - Avg R: 1.4\n\n3. **Breakout** — Consider widening stop by 0.2 ATR\n   - Recent whipsaws suggest stops are too tight for current volatility\n\n⚠️ *These are suggestions only. Any changes require your explicit confirmation and will be audited.*`,
  
  forecast: `**24h Probabilistic Scenarios for BTC**\n\n📈 **Bullish (45% probability)**\n- Target: $106,000 - $108,000\n- Catalyst: Continuation of momentum, potential short squeeze above $105,500\n- Key level: Break above $105,200 confirms\n\n📊 **Consolidation (35% probability)**\n- Range: $103,500 - $105,500\n- Pattern: Healthy pullback within uptrend, accumulation at support\n\n📉 **Bearish (20% probability)**\n- Target: $101,000 - $103,000\n- Trigger: Break below $103,200 with volume\n- Risk event: Unexpected macro data or regulatory news\n\n⚠️ *These are model-generated probabilities, not certainties. Markets carry risk of total loss. This is not financial advice.*`,
};

function getAIResponse(input: string): string {
  const lower = input.toLowerCase();
  if (lower.includes("regime") || lower.includes("market")) return AI_RESPONSES.regime;
  if (lower.includes("risk") || lower.includes("status")) return AI_RESPONSES.risk;
  if (lower.includes("btc") || lower.includes("bitcoin") || lower.includes("momentum")) return AI_RESPONSES.btc;
  if (lower.includes("strateg") || lower.includes("suggest") || lower.includes("adjust")) return AI_RESPONSES.strategy;
  if (lower.includes("forecast") || lower.includes("scenario") || lower.includes("predict")) return AI_RESPONSES.forecast;
  return `I can help with:\n• **Market analysis** — regime, conditions, momentum\n• **Risk monitoring** — drawdown, exposure, limits\n• **Trade explanations** — why signals were generated or rejected\n• **Strategy suggestions** — performance-based adjustments\n• **Scenario forecasting** — probabilistic outlooks\n\nWhat would you like to know?`;
}

export function CopilotChat() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      content: "Hello! I'm your AI Trading Copilot. I have real-time access to your portfolio, signals, risk state, and market data. Ask me anything about your trading activity or market conditions.",
      timestamp: Date.now(),
    },
  ]);
  const [input, setInput] = useState("");
  const [isTyping, setIsTyping] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSend = async () => {
    if (!input.trim()) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: "user",
      content: input.trim(),
      timestamp: Date.now(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setIsTyping(true);

    // Simulate AI thinking delay
    await new Promise((resolve) => setTimeout(resolve, 1000 + Math.random() * 1500));

    const response = getAIResponse(userMsg.content);
    const assistantMsg: Message = {
      id: (Date.now() + 1).toString(),
      role: "assistant",
      content: response,
      timestamp: Date.now(),
    };

    setIsTyping(false);
    setMessages((prev) => [...prev, assistantMsg]);
  };

  return (
    <div className="bg-panel border border-white/5 rounded-xl flex flex-col h-[500px]">
      {/* Header */}
      <div className="flex items-center gap-2 px-4 py-3 border-b border-white/5">
        <Sparkles size={14} className="text-teal" />
        <h3 className="text-sm font-medium">AI Copilot</h3>
        <span className="text-[10px] text-muted ml-auto">RAG + Platform State</span>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <AnimatePresence>
          {messages.map((msg) => (
            <motion.div
              key={msg.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className={cn("flex gap-2", msg.role === "user" && "flex-row-reverse")}
            >
              <div className={cn(
                "w-6 h-6 rounded-full flex items-center justify-center shrink-0",
                msg.role === "assistant" ? "bg-teal/15" : "bg-blue/15"
              )}>
                {msg.role === "assistant" ? (
                  <Bot size={12} className="text-teal" />
                ) : (
                  <User size={12} className="text-blue" />
                )}
              </div>
              <div className={cn(
                "max-w-[80%] rounded-xl px-3 py-2 text-xs leading-relaxed",
                msg.role === "assistant"
                  ? "bg-white/5 text-white/90"
                  : "bg-blue/15 text-white/90"
              )}>
                <div className="whitespace-pre-wrap">{msg.content}</div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>

        {isTyping && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex gap-2"
          >
            <div className="w-6 h-6 rounded-full bg-teal/15 flex items-center justify-center">
              <Bot size={12} className="text-teal" />
            </div>
            <div className="bg-white/5 rounded-xl px-3 py-2">
              <div className="flex gap-1">
                <span className="w-1.5 h-1.5 bg-teal/60 rounded-full animate-bounce" style={{ animationDelay: "0ms" }} />
                <span className="w-1.5 h-1.5 bg-teal/60 rounded-full animate-bounce" style={{ animationDelay: "150ms" }} />
                <span className="w-1.5 h-1.5 bg-teal/60 rounded-full animate-bounce" style={{ animationDelay: "300ms" }} />
              </div>
            </div>
          </motion.div>
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Suggestions */}
      {messages.length <= 2 && (
        <div className="px-4 pb-2 flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => {
                setInput(s);
              }}
              className="text-[10px] px-2 py-1 rounded-full border border-white/10 text-muted hover:text-white hover:border-teal/30 transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input */}
      <div className="p-3 border-t border-white/5">
        <div className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            placeholder="Ask about trades, risk, strategies..."
            className="flex-1 bg-white/5 border border-white/10 rounded-lg px-3 py-2 text-xs text-white placeholder:text-muted focus:outline-none focus:border-teal/30 transition-colors"
          />
          <button
            onClick={handleSend}
            disabled={!input.trim()}
            className="px-3 py-2 bg-teal/15 text-teal rounded-lg hover:bg-teal/25 disabled:opacity-30 transition-colors"
          >
            <Send size={14} />
          </button>
        </div>
      </div>
    </div>
  );
}
