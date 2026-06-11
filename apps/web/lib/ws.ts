// WebSocket client for live channels (equity, positions, signals, risk, regime, heatmap).
// Auto-reconnects and re-subscribes; backfill via REST is done by the caller.

type Handler = (data: unknown) => void;

const WS_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000")
  .replace(/^http/, "ws") + "/api/v1/stream";

export class LiveSocket {
  private ws?: WebSocket;
  private handlers = new Map<string, Set<Handler>>();
  private channels = new Set<string>();
  private pingTimer?: ReturnType<typeof setInterval>;

  connect(token: string) {
    this.ws = new WebSocket(`${WS_URL}?token=${encodeURIComponent(token)}`);
    this.ws.onopen = () => {
      this.channels.forEach((c) => this.send("subscribe", c));
      this.pingTimer = setInterval(() => this.send("ping", ""), 15000);
    };
    this.ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data);
      const set = this.handlers.get(msg.channel);
      set?.forEach((h) => h(msg.data));
    };
    this.ws.onclose = () => {
      if (this.pingTimer) clearInterval(this.pingTimer);
      setTimeout(() => this.connect(token), 1500); // reconnect
    };
  }

  private send(action: string, channel: string) {
    this.ws?.readyState === WebSocket.OPEN &&
      this.ws.send(JSON.stringify({ action, channel }));
  }

  subscribe(channel: string, handler: Handler) {
    this.channels.add(channel);
    if (!this.handlers.has(channel)) this.handlers.set(channel, new Set());
    this.handlers.get(channel)!.add(handler);
    this.send("subscribe", channel);
    return () => this.handlers.get(channel)?.delete(handler);
  }
}

export const liveSocket = new LiveSocket();
