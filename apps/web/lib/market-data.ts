// Real market data from CoinGecko (free, no API key needed for basic use)
// and Binance public API for real-time prices

export interface CryptoPrice {
  id: string;
  symbol: string;
  name: string;
  current_price: number;
  price_change_percentage_24h: number;
  price_change_percentage_7d_in_currency?: number;
  market_cap: number;
  total_volume: number;
  high_24h: number;
  low_24h: number;
  image: string;
  sparkline_in_7d?: { price: number[] };
}

export interface OHLCVCandle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface OrderBookEntry {
  price: number;
  qty: number;
}

export interface OrderBook {
  bids: OrderBookEntry[];
  asks: OrderBookEntry[];
  lastUpdateId: number;
}

export interface BinanceTicker {
  symbol: string;
  priceChange: string;
  priceChangePercent: string;
  lastPrice: string;
  highPrice: string;
  lowPrice: string;
  volume: string;
  quoteVolume: string;
}

// CoinGecko - top crypto prices with sparkline
export async function fetchCryptoPrices(count = 20): Promise<CryptoPrice[]> {
  const res = await fetch(
    `https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=${count}&page=1&sparkline=true&price_change_percentage=7d`,
    { next: { revalidate: 30 } }
  );
  if (!res.ok) throw new Error(`CoinGecko API error: ${res.status}`);
  return res.json();
}

// Binance - real-time klines (OHLCV)
export async function fetchKlines(
  symbol: string = "BTCUSDT",
  interval: string = "1h",
  limit: number = 100
): Promise<OHLCVCandle[]> {
  const res = await fetch(
    `https://api.binance.com/api/v3/klines?symbol=${symbol}&interval=${interval}&limit=${limit}`
  );
  if (!res.ok) throw new Error(`Binance klines error: ${res.status}`);
  const data = await res.json();
  return data.map((k: any[]) => ({
    time: k[0] / 1000,
    open: parseFloat(k[1]),
    high: parseFloat(k[2]),
    low: parseFloat(k[3]),
    close: parseFloat(k[4]),
    volume: parseFloat(k[5]),
  }));
}

// Binance - order book depth
export async function fetchOrderBook(symbol: string = "BTCUSDT", limit: number = 20): Promise<OrderBook> {
  const res = await fetch(
    `https://api.binance.com/api/v3/depth?symbol=${symbol}&limit=${limit}`
  );
  if (!res.ok) throw new Error(`Binance depth error: ${res.status}`);
  const data = await res.json();
  return {
    bids: data.bids.map((b: string[]) => ({ price: parseFloat(b[0]), qty: parseFloat(b[1]) })),
    asks: data.asks.map((a: string[]) => ({ price: parseFloat(a[0]), qty: parseFloat(a[1]) })),
    lastUpdateId: data.lastUpdateId,
  };
}

// Binance - 24hr ticker
export async function fetchTickers(symbols?: string[]): Promise<BinanceTicker[]> {
  const url = symbols
    ? `https://api.binance.com/api/v3/ticker/24hr?symbols=${JSON.stringify(symbols)}`
    : `https://api.binance.com/api/v3/ticker/24hr`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`Binance ticker error: ${res.status}`);
  return res.json();
}

// Binance WebSocket for live price stream
export function createBinanceWS(
  symbols: string[],
  onMessage: (data: { symbol: string; price: number; time: number }) => void
): WebSocket | null {
  if (typeof window === "undefined") return null;
  
  const streams = symbols.map((s) => `${s.toLowerCase()}@trade`).join("/");
  const ws = new WebSocket(`wss://stream.binance.com:9443/stream?streams=${streams}`);

  ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    if (msg.data) {
      onMessage({
        symbol: msg.data.s,
        price: parseFloat(msg.data.p),
        time: msg.data.T,
      });
    }
  };

  ws.onerror = (err) => console.error("Binance WS error:", err);

  return ws;
}

// Fear & Greed Index (Alternative.me - free)
export async function fetchFearGreed(): Promise<{ value: number; classification: string }> {
  const res = await fetch("https://api.alternative.me/fng/?limit=1");
  if (!res.ok) throw new Error(`Fear/Greed API error: ${res.status}`);
  const data = await res.json();
  return {
    value: parseInt(data.data[0].value),
    classification: data.data[0].value_classification,
  };
}

// CoinGecko - global market data
export async function fetchGlobalData(): Promise<{
  total_market_cap: number;
  total_volume: number;
  market_cap_change_percentage_24h: number;
  btc_dominance: number;
}> {
  const res = await fetch("https://api.coingecko.com/api/v3/global", { next: { revalidate: 60 } });
  if (!res.ok) throw new Error(`CoinGecko global error: ${res.status}`);
  const data = await res.json();
  return {
    total_market_cap: data.data.total_market_cap.usd,
    total_volume: data.data.total_volume.usd,
    market_cap_change_percentage_24h: data.data.market_cap_change_percentage_24h_usd,
    btc_dominance: data.data.market_cap_percentage.btc,
  };
}
