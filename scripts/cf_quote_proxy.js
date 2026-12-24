/**
 * Optional Zero-Cost Cloudflare Worker Quote Proxy (100,000 req/day FREE)
 * Enables 5-second intraday live quotes on static GitHub Pages across ALL
 * 10 holdings + VIX + US 10Y + DXY + HKEX 9008.HK with zero API keys.
 *
 * Deploy in 60 seconds:
 *   1. Visit https://dash.cloudflare.com -> Workers & Pages -> Create Worker
 *   2. Paste this file, click Deploy, copy your https://<name>.workers.dev URL
 *   3. Paste the URL into Live Monitor -> "Live Feed" -> Custom Proxy URL
 */
export default {
  async fetch(request) {
    const cors = {
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Allow-Methods": "GET, OPTIONS",
      "Content-Type": "application/json",
      "Cache-Control": "public, max-age=4"
    };
    if (request.method === "OPTIONS") return new Response(null, { headers: cors });

    const url = new URL(request.url);
    const symbolsParam = url.searchParams.get("symbols") || "SCHG,BRK-B,TSM,LLY,HWM,AMZN,MSFT,GLDM,IBIT,SGOV,SPY,QQQ,^VIX,^TNX,DX-Y.NYB,9008.HK,BTC-USD,GC=F";
    const symbols = symbolsParam.split(",").map(s => s.trim()).filter(Boolean).slice(0, 24);

    const results = {};
    await Promise.all(symbols.map(async (sym) => {
      try {
        const yUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(sym)}?interval=1m&range=1d`;
        const resp = await fetch(yUrl, { headers: { "User-Agent": "Mozilla/5.0" } });
        if (!resp.ok) return;
        const data = await resp.json();
        const meta = data?.chart?.result?.[0]?.meta;
        if (!meta || meta.regularMarketPrice == null) return;
        const px = Number(meta.regularMarketPrice);
        const prev = Number(meta.chartPreviousClose ?? meta.previousClose ?? px);
        const chgPct = prev > 0 ? ((px / prev) - 1) * 100 : 0;
        results[sym] = {
          price: Number(px.toFixed(px < 5 ? 4 : 2)),
          prev_close: Number(prev.toFixed(px < 5 ? 4 : 2)),
          chg_1d_pct: Number(chgPct.toFixed(2)),
          market_state: meta.marketState || "REGULAR"
        };
      } catch (_) {}
    }));

    return new Response(JSON.stringify({ ts: new Date().toISOString(), quotes: results }), { headers: cors });
  }
};
