/**
 * Production Cloudflare Worker Quote Proxy (Zero-API-Key, 4s Edge Cache)
 * Powers 5–10 second intraday live quotes on the Quantamental Barbell Monitor
 * across all 10 holdings + SPY, QQQ, ^VIX, ^TNX, DX-Y.NYB, 9008.HK, BTC-USD, GC=F.
 *
 * Deployed with compatibility_date = 2026-12-24 and Workers Logs + Traces enabled.
 */

const DEFAULT_SYMBOLS = [
  "SCHG", "BRK-B", "TSM", "LLY", "HWM", "AMZN", "MSFT", "GLDM", "IBIT", "SGOV",
  "SPY", "QQQ", "^VIX", "^TNX", "DX-Y.NYB", "9008.HK", "BTC-USD", "GC=F"
];

const SYMBOL_RE = /^[A-Z0-9.\-^=]{1,14}$/i;
const CACHE_TTL_SEC = 4;

async function fetchYahooSymbol(sym) {
  const hosts = ["query1.finance.yahoo.com", "query2.finance.yahoo.com"];
  for (const host of hosts) {
    try {
      const yUrl = `https://${host}/v8/finance/chart/${encodeURIComponent(sym)}?interval=1m&range=1d`;
      const resp = await fetch(yUrl, {
        headers: {
          "User-Agent": "Mozilla/5.0 (compatible; QuantamentalMonitor/1.0)",
          "Accept": "application/json"
        },
        signal: AbortSignal.timeout(4500)
      });
      if (!resp.ok) continue;
      const data = await resp.json();
      const meta = data?.chart?.result?.[0]?.meta;
      if (!meta || meta.regularMarketPrice == null) continue;
      const px = Number(meta.regularMarketPrice);
      const prev = Number(meta.chartPreviousClose ?? meta.previousClose ?? px);
      const chgPct = prev > 0 ? ((px / prev) - 1) * 100 : 0;
      const decimals = px < 5 ? 4 : 2;
      return {
        price: Number(px.toFixed(decimals)),
        prev_close: Number(prev.toFixed(decimals)),
        chg_1d_pct: Number(chgPct.toFixed(2)),
        market_state: meta.marketState || "REGULAR",
        currency: meta.currency || "USD"
      };
    } catch (_) {
      // Fall through to secondary Yahoo host
    }
  }
  if (sym === "BTC-USD") {
    try {
      const r = await fetch("https://api.coinbase.com/v2/prices/BTC-USD/spot", {
        signal: AbortSignal.timeout(3000)
      });
      if (r.ok) {
        const j = await r.json();
        const spot = Number(j?.data?.amount);
        if (spot > 0) {
          return { price: Number(spot.toFixed(2)), prev_close: null, chg_1d_pct: null, market_state: "REGULAR", currency: "USD" };
        }
      }
    } catch (_) {}
  }
  return null;
}

export default {
  async fetch(request, env, ctx) {
    const corsHeaders = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, OPTIONS",
      "Access-Control-Allow-Headers": "Content-Type",
      "Content-Type": "application/json; charset=utf-8"
    };

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders });
    }
    if (request.method !== "GET") {
      return new Response(JSON.stringify({ error: "Method not allowed" }), { status: 405, headers: corsHeaders });
    }

    const url = new URL(request.url);
    if (url.pathname === "/health") {
      return new Response(JSON.stringify({ ok: true, service: "quantamental-quote-proxy", ts: new Date().toISOString() }), { headers: corsHeaders });
    }

    const rawParam = url.searchParams.get("symbols");
    const symbols = rawParam
      ? [...new Set(rawParam.split(",").map(s => s.trim().toUpperCase()).filter(s => SYMBOL_RE.test(s)))].slice(0, 20)
      : DEFAULT_SYMBOLS;

    if (symbols.length === 0) {
      return new Response(JSON.stringify({ error: "No valid symbols supplied" }), { status: 400, headers: corsHeaders });
    }

    const cacheKey = new Request(`https://cache.internal/quotes?s=${encodeURIComponent(symbols.join(","))}`);
    const cache = caches.default;
    const cached = await cache.match(cacheKey);
    if (cached) {
      const hitHeaders = new Headers(cached.headers);
      hitHeaders.set("X-Quote-Cache", "HIT");
      return new Response(cached.body, { status: 200, headers: hitHeaders });
    }

    const t0 = Date.now();
    const entries = await Promise.all(
      symbols.map(async (sym) => [sym, await fetchYahooSymbol(sym)])
    );
    const quotes = {};
    let okCount = 0;
    for (const [sym, q] of entries) {
      if (q) {
        quotes[sym] = q;
        okCount++;
      }
    }

    const body = JSON.stringify({
      ts: new Date().toISOString(),
      ok_count: okCount,
      requested_count: symbols.length,
      quotes
    });

    console.log(JSON.stringify({
      event: "quote_proxy_fetch",
      requested: symbols.length,
      resolved: okCount,
      elapsed_ms: Date.now() - t0
    }));

    const resp = new Response(body, {
      status: 200,
      headers: {
        ...corsHeaders,
        "Cache-Control": `public, max-age=${CACHE_TTL_SEC}`,
        "X-Quote-Cache": "MISS"
      }
    });
    ctx.waitUntil(cache.put(cacheKey, resp.clone()));
    return resp;
  }
};
