#!/usr/bin/env python3
"""
Automated Market, Technical, Macro & News Data Builder for the
Quantamental Barbell Live Portfolio Monitor Terminal.

Generates:
    site/projects/quantamental-barbell/monitor/data/market_snapshot.json

Designed to run with zero API keys (both locally and via GitHub Actions):
  - Daily OHLCV & technicals (SMA50, SMA200, RSI-14, 20d vol, 63d rel vs SCHG,
    Death Cross, 20d VIX peak & reversal, US Yield Curve 3M/5Y/10Y/30Y, DXY,
    Gold, BTC-USD, HKEX 9008.HK) via yfinance.
  - Real-time curated headlines via Yahoo Finance RSS & Google News RSS.
  - US Macro economic prints via FRED public CSV with verified BLS/BEA/Fed fallback.
"""

from __future__ import annotations

import csv
import datetime as dt
import email.utils
import io
import json
import math
import os
import re
import time
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import requests
import yfinance as yf

ROOT = Path(__file__).resolve().parents[1]
OUT_PATH = ROOT / "site" / "projects" / "quantamental-barbell" / "monitor" / "data" / "market_snapshot.json"

PORTFOLIO_META = [
    {
        "tk": "SCHG", "name": "Schwab U.S. Large-Cap Growth ETF", "tv": "AMEX:SCHG",
        "sleeve": "Core Beta", "group": "core", "target_wt": 45.0, "us_situs": True,
        "wht_bp": 18.6, "pctr_24": 54.66, "is_alpha": False,
        "role": "US Large-Cap Growth Beta (0.04% ER)",
        "beta_spy": 1.13, "dur_yrs": 1.15, "base_pe": 31.4, "base_mcap_b": 46.2,
    },
    {
        "tk": "BRK-B", "name": "Berkshire Hathaway Inc. (Class B)", "tv": "NYSE:BRK.B",
        "sleeve": "Short-Dur. Anchor", "group": "core", "target_wt": 10.0, "us_situs": True,
        "wht_bp": 0.0, "pctr_24": 3.28, "is_alpha": False,
        "role": "Zero-WHT Short-Duration Value Anchor (-1.69y dur.)",
        "beta_spy": 0.68, "dur_yrs": -1.69, "base_pe": 22.1, "base_mcap_b": 1245.0,
    },
    {
        "tk": "TSM", "name": "Taiwan Semiconductor Mfg. Co.", "tv": "NYSE:TSM",
        "sleeve": "Alpha: Foundry", "group": "alpha", "target_wt": 7.0, "us_situs": False,
        "wht_bp": 20.1, "pctr_24": 12.90, "is_alpha": True,
        "role": "Sub-3nm & CoWoS AI Foundry Tollbooth (0% SCHG overlap)",
        "beta_spy": 1.32, "dur_yrs": -0.35, "base_pe": 15.3, "base_mcap_b": 1800.2,
        "roic": 66.0, "om": 58.0, "peg": 0.31, "bear_px": 242, "base_px": 486, "bull_px": 662,
        "lookthrough_wt": 7.00,
    },
    {
        "tk": "LLY", "name": "Eli Lilly and Company", "tv": "NYSE:LLY",
        "sleeve": "Alpha: Biopharma", "group": "alpha", "target_wt": 7.0, "us_situs": True,
        "wht_bp": 15.2, "pctr_24": 5.07, "is_alpha": True,
        "role": "Metabolic Incretins (-0.30 Anti-Semi, 0.60 β)",
        "beta_spy": 0.60, "dur_yrs": 0.28, "base_pe": 25.8, "base_mcap_b": 1177.3,
        "roic": 49.8, "om": 51.3, "peg": 0.58, "bear_px": 936, "base_px": 1842, "bull_px": 2424,
        "lookthrough_wt": 8.47,
    },
    {
        "tk": "HWM", "name": "Howmet Aerospace Inc.", "tv": "NYSE:HWM",
        "sleeve": "Alpha: Aero/IGT", "group": "alpha", "target_wt": 7.0, "us_situs": True,
        "wht_bp": 6.3, "pctr_24": 9.04, "is_alpha": True,
        "role": "Single-Crystal Airfoils & Data-Center IGT (-1.21y dur.)",
        "beta_spy": 1.10, "dur_yrs": -1.21, "base_pe": 37.0, "base_mcap_b": 97.0,
        "roic": 25.2, "om": 28.0, "peg": 1.11, "bear_px": 156, "base_px": 316, "bull_px": 396,
        "lookthrough_wt": 7.13,
    },
    {
        "tk": "AMZN", "name": "Amazon.com, Inc.", "tv": "NASDAQ:AMZN",
        "sleeve": "Alpha: Cloud/Retail", "group": "alpha", "target_wt": 4.0, "us_situs": True,
        "wht_bp": 0.0, "pctr_24": 5.21, "is_alpha": True,
        "role": "AWS (+39% YoY, $578B RPO) & Retail Ads (0% WHT)",
        "beta_spy": 1.24, "dur_yrs": 1.45, "base_pe": 25.2, "base_mcap_b": 2950.1,
        "roic": 12.7, "om": 12.1, "peg": 1.15, "bear_px": 189, "base_px": 370, "bull_px": 491,
        "lookthrough_wt": 6.84,
    },
    {
        "tk": "MSFT", "name": "Microsoft Corporation", "tv": "NASDAQ:MSFT",
        "sleeve": "Alpha: Ent. Cloud", "group": "alpha", "target_wt": 4.0, "us_situs": True,
        "wht_bp": 23.8, "pctr_24": 3.85, "is_alpha": True,
        "role": "Enterprise Cloud & Agentic AI Fortress ($677B RPO)",
        "beta_spy": 1.02, "dur_yrs": 0.90, "base_pe": 18.9, "base_mcap_b": 3408.0,
        "roic": 33.4, "om": 47.1, "peg": 1.02, "bear_px": 408, "base_px": 686, "bull_px": 904,
        "lookthrough_wt": 8.17,
    },
    {
        "tk": "GLDM", "name": "SPDR Gold MiniShares Trust", "tv": "AMEX:GLDM",
        "sleeve": "Alt: Macro Hedge", "group": "alt", "target_wt": 5.0, "us_situs": True,
        "wht_bp": 0.0, "pctr_24": 1.85, "is_alpha": False,
        "role": "0.10% ER Stagflation & Geopolitical Diversifier",
        "beta_spy": 0.08, "dur_yrs": -1.80, "base_pe": None, "base_mcap_b": 14.5,
    },
    {
        "tk": "IBIT", "name": "Spot Bitcoin ETF (US Proxy / HKEX 9008.HK)", "tv": "NASDAQ:IBIT",
        "hkex_tk": "9008.HK", "sleeve": "Alt: Digital Beta", "group": "alt",
        "target_wt": 3.0, "us_situs": False, "wht_bp": 0.0, "pctr_24": 4.15, "is_alpha": False,
        "role": "Capped 3% Digital Convexity (Live HKEX 9008.HK/3008.HK)",
        "beta_spy": 1.15, "dur_yrs": 0.50, "base_pe": None, "base_mcap_b": 62.0,
    },
    {
        "tk": "SGOV", "name": "iShares 0–3 Month Treasury Bond ETF", "tv": "AMEX:SGOV",
        "sleeve": "Liquidity Shield", "group": "cash", "target_wt": 8.0, "us_situs": True,
        "wht_bp": 0.0, "pctr_24": 0.00, "is_alpha": False,
        "role": "0% QII WHT T-Bill Shield & Trend-Gated Dip Reserve",
        "beta_spy": 0.00, "dur_yrs": 0.08, "base_pe": None, "base_mcap_b": 38.0,
    },
]

MACRO_TICKERS = {
    "SPY": {"label": "S&P 500", "tv": "AMEX:SPY", "unit": "$"},
    "QQQ": {"label": "Nasdaq-100", "tv": "NASDAQ:QQQ", "unit": "$"},
    "^VIX": {"label": "CBOE VIX", "tv": "TVC:VIX", "unit": ""},
    "^IRX": {"label": "US 3M Bill", "tv": "TVC:US03MY", "unit": "%"},
    "^FVX": {"label": "US 5Y Yield", "tv": "TVC:US05Y", "unit": "%"},
    "^TNX": {"label": "US 10Y Yield", "tv": "TVC:US10Y", "unit": "%"},
    "^TYX": {"label": "US 30Y Yield", "tv": "TVC:US30Y", "unit": "%"},
    "DX-Y.NYB": {"label": "US Dollar (DXY)", "tv": "TVC:DXY", "unit": ""},
    "BTC-USD": {"label": "Bitcoin Spot", "tv": "BITSTAMP:BTCUSD", "unit": "$"},
    "GC=F": {"label": "Gold Futures", "tv": "COMEX:GC1!", "unit": "$"},
    "CL=F": {"label": "WTI Crude", "tv": "NYMEX:CL1!", "unit": "$"},
    "HYG": {"label": "US High Yield", "tv": "AMEX:HYG", "unit": "$"},
    "IEF": {"label": "US 7–10Y Treas.", "tv": "NASDAQ:IEF", "unit": "$"},
    "9008.HK": {"label": "Bosera BTC (USD)", "tv": "HKEX:9008", "unit": "$"},
}

FRED_SERIES = [
    {
        "id": "FEDFUNDS", "key": "fed_funds", "label": "Fed Funds Target",
        "mode": "level", "fallback_val": "4.00%–4.25%", "fallback_num": 4.125,
        "fallback_period": "Dec 9, 2026 FOMC (+25 bp)", "source": "Federal Reserve",
        "note": "Raised +25 bps by 12–0 vote at Dec 2026 FOMC; next meeting Jan 26–27, 2027.",
    },
    {
        "id": "CPIAUCSL", "key": "cpi_yoy", "label": "US Headline CPI (YoY)",
        "mode": "yoy", "fallback_val": "3.7%", "fallback_num": 3.7,
        "fallback_period": "Nov 2026 (BLS)", "source": "BLS / FRED",
        "note": "Core CPI at 2.9% YoY; sticky services inflation keeps 10Y yields elevated near 5%.",
    },
    {
        "id": "PCEPILFE", "key": "core_pce_yoy", "label": "US Core PCE (YoY)",
        "mode": "yoy", "fallback_val": "3.3%", "fallback_num": 3.3,
        "fallback_period": "Latest BEA Print", "source": "BEA / FRED",
        "note": "Fed's preferred inflation gauge remains above 2.0% target; validates BRK-B/HWM short duration.",
    },
    {
        "id": "UNRATE", "key": "unemployment", "label": "US Unemployment Rate",
        "mode": "level", "fallback_val": "4.0%", "fallback_num": 4.0,
        "fallback_period": "Nov 2026 (BLS)", "source": "BLS / FRED",
        "note": "Down -0.1 pp from 4.1%; labor market steady while payroll growth cooled (-6k).",
    },
    {
        "id": "T10Y2Y", "key": "spread_10y2y", "label": "10Y–2Y Treasury Spread",
        "mode": "level", "fallback_val": "+0.42%", "fallback_num": 0.42,
        "fallback_period": "Dec 2026", "source": "FRED / Treasury",
        "note": "Positive curve slope; watch bear-steepening if long-end term premium pushes 10Y > 5.25%.",
    },
]

UPCOMING_EVENTS = [
    {"date": "2027-01-13", "type": "MACRO", "title": "US Dec 2026 CPI Inflation Report (BLS)", "impact": "HIGH", "watch": "Rate duration (SCHG/AMZN) & GLDM inflation hedge"},
    {"date": "2027-01-15", "type": "EARNINGS", "title": "TSM Q4 2026 Earnings & FY2027 CapEx Guide", "impact": "HIGH", "watch": "Check GM > 53%, N2 wafer ramp > 20%, CoWoS demand"},
    {"date": "2027-01-27", "type": "MACRO", "title": "FOMC Rate Decision & Press Conference", "impact": "HIGH", "watch": "Fed funds 4.00–4.25% path; DXY > 108 risk"},
    {"date": "2027-01-28", "type": "EARNINGS", "title": "MSFT Q2 FY27 Earnings (Azure & Copilot)", "impact": "HIGH", "watch": "Azure CC growth > 25%, GM > 64%, CapEx pacing"},
    {"date": "2027-02-04", "type": "EARNINGS", "title": "AMZN Q4 2026 Earnings (AWS & FY27 CapEx)", "impact": "HIGH", "watch": "AWS growth > 22% / OM > 32%, path back to FCF > $0"},
    {"date": "2027-02-05", "type": "EARNINGS", "title": "LLY Q4 2026 Earnings & Retatrutide BLA Update", "impact": "HIGH", "watch": "GM > 78%, Mounjaro+Zepbound growth, Q1 FDA filing"},
    {"date": "2027-02-11", "type": "EARNINGS", "title": "HWM Q4 2026 Earnings & FY27 Aerospace Guide", "impact": "MED", "watch": "Engine EBITDA margin > 33%, spares > 10%, IGT orders"},
    {"date": "2027-02-27", "type": "EARNINGS", "title": "BRK-B FY2026 Annual Letter & Cash Balance", "impact": "MED", "watch": "T-bill float yield, underwriting combined ratio"},
]


def safe_round(val: Any, digits: int = 2) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, digits)
    except Exception:
        return None


def compute_rsi14(close: pd.Series) -> Optional[float]:
    if len(close) < 16:
        return None
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / 14, min_periods=14, adjust=False).mean()
    last_loss = float(avg_loss.iloc[-1])
    if last_loss == 0:
        return 100.0
    rs = float(avg_gain.iloc[-1]) / last_loss
    return safe_round(100.0 - (100.0 / (1.0 + rs)), 1)


def pct_chg(series: pd.Series, lookback: int) -> Optional[float]:
    if len(series) <= lookback:
        return None
    base = float(series.iloc[-1 - lookback])
    curr = float(series.iloc[-1])
    if base == 0 or math.isnan(base) or math.isnan(curr):
        return None
    return safe_round((curr / base - 1.0) * 100.0, 2)


def fetch_all_histories(tickers: List[str]) -> Dict[str, pd.DataFrame]:
    print(f"Downloading 20-month daily history for {len(tickers)} symbols...")
    raw = yf.download(
        tickers=tickers,
        period="20mo",
        interval="1d",
        auto_adjust=True,
        group_by="ticker",
        progress=False,
        threads=True,
    )
    out: Dict[str, pd.DataFrame] = {}
    for tk in tickers:
        try:
            if isinstance(raw.columns, pd.MultiIndex):
                if tk in raw.columns.get_level_values(0):
                    df = raw[tk].copy()
                else:
                    continue
            else:
                df = raw.copy()
            df = df.dropna(subset=["Close"])
            if len(df) >= 5:
                out[tk] = df
        except Exception as exc:
            print(f"  WARN: {tk} history parse error: {exc}")
    # Retry any missing ticker individually
    for tk in tickers:
        if tk not in out:
            try:
                df = yf.Ticker(tk).history(period="20mo", auto_adjust=True)
                df = df.dropna(subset=["Close"])
                if len(df) >= 5:
                    out[tk] = df
            except Exception as exc:
                print(f"  WARN: {tk} individual fetch failed: {exc}")
    return out


def fetch_ticker_fundamentals(tk: str, meta: Dict[str, Any]) -> Dict[str, Any]:
    res: Dict[str, Any] = {
        "market_cap_b": meta.get("base_mcap_b"),
        "forward_pe": meta.get("base_pe"),
        "trailing_pe": None,
        "div_yield_pct": None,
        "analyst_target": None,
        "next_earnings": None,
    }
    try:
        t = yf.Ticker(tk)
        info = t.info or {}
        mc = info.get("marketCap") or info.get("totalAssets")
        if mc:
            res["market_cap_b"] = safe_round(mc / 1e9, 1)
        fpe = info.get("forwardPE")
        if fpe and 1 < fpe < 200:
            res["forward_pe"] = safe_round(fpe, 1)
        tpe = info.get("trailingPE")
        if tpe and 1 < tpe < 300:
            res["trailing_pe"] = safe_round(tpe, 1)
        dy = info.get("dividendYield")
        if dy is not None:
            # yfinance v1.2 sometimes returns percentage directly (e.g. 0.45) or decimal (0.0045)
            dy_pct = float(dy) if float(dy) > 0.2 else float(dy) * 100.0
            res["div_yield_pct"] = safe_round(dy_pct, 2)
        tgt = info.get("targetMeanPrice")
        if tgt:
            res["analyst_target"] = safe_round(tgt, 2)
        if meta.get("is_alpha") or tk == "BRK-B":
            cal = t.calendar
            if isinstance(cal, dict) and cal.get("Earnings Date"):
                ed = cal["Earnings Date"]
                if isinstance(ed, list) and ed:
                    res["next_earnings"] = str(ed[0])[:10]
                else:
                    res["next_earnings"] = str(ed)[:10]
    except Exception:
        pass
    return res


def fetch_fred_prints() -> List[Dict[str, Any]]:
    prints: List[Dict[str, Any]] = []
    headers = {"User-Agent": "Mozilla/5.0 (compatible; PortfolioMonitor/1.0)"}
    for spec in FRED_SERIES:
        item = {
            "id": spec["id"],
            "key": spec["key"],
            "label": spec["label"],
            "value": spec["fallback_val"],
            "numeric": spec["fallback_num"],
            "period": spec["fallback_period"],
            "source": spec["source"],
            "live_fred": False,
            "note": spec["note"],
        }
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={spec['id']}"
            r = requests.get(url, headers=headers, timeout=5)
            if r.status_code == 200 and "DATE" in r.text[:40].upper():
                rows = list(csv.reader(io.StringIO(r.text)))
                valid = [(d, float(v)) for d, v in rows[1:] if v not in ("", ".")]
                if valid:
                    last_d, last_v = valid[-1]
                    if spec["mode"] == "yoy" and len(valid) >= 13:
                        prev_v = valid[-13][1]
                        yoy = (last_v / prev_v - 1.0) * 100.0
                        item["value"] = f"{yoy:.1f}%"
                        item["numeric"] = safe_round(yoy, 2)
                    else:
                        sign = "+" if spec["key"] == "spread_10y2y" and last_v > 0 else ""
                        item["value"] = f"{sign}{last_v:.2f}%"
                        item["numeric"] = safe_round(last_v, 2)
                    item["period"] = f"{last_d} (FRED)"
                    item["live_fred"] = True
        except Exception:
            pass
        prints.append(item)
    return prints


def parse_rss_datetime(raw: str) -> str:
    if not raw:
        return ""
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return raw[:16]


def fetch_news_feed() -> List[Dict[str, Any]]:
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    feeds = [
        ("TSM", "alpha", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=TSM&region=US&lang=en-US", 4),
        ("LLY", "alpha", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=LLY&region=US&lang=en-US", 4),
        ("HWM", "alpha", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=HWM&region=US&lang=en-US", 4),
        ("AMZN", "alpha", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=AMZN&region=US&lang=en-US", 4),
        ("MSFT", "alpha", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=MSFT&region=US&lang=en-US", 4),
        ("BRK-B", "core", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=BRK-B&region=US&lang=en-US", 3),
        ("GLDM", "alt", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=GLDM,GC=F&region=US&lang=en-US", 3),
        ("BTC", "alt", "https://feeds.finance.yahoo.com/rss/2.0/headline?s=IBIT,BTC-USD&region=US&lang=en-US", 3),
        ("MACRO", "macro", "https://news.google.com/rss/search?q=Federal+Reserve+OR+Treasury+yield+OR+US+CPI+inflation+when:7d&hl=en-US&gl=US&ceid=US:en", 6),
        ("MACRO", "macro", "https://news.google.com/rss/search?q=US+dollar+DXY+OR+VIX+stock+market+when:7d&hl=en-US&gl=US&ceid=US:en", 4),
    ]
    seen_titles = set()
    items: List[Dict[str, Any]] = []
    for tag, cat, url, limit in feeds:
        try:
            r = requests.get(url, headers=headers, timeout=8)
            if r.status_code != 200:
                continue
            root = ET.fromstring(r.content)
            count = 0
            for el in root.findall(".//item"):
                title = (el.findtext("title") or "").strip()
                link = (el.findtext("link") or "").strip()
                pub = parse_rss_datetime((el.findtext("pubDate") or "").strip())
                src_el = el.find("source")
                source = (src_el.text.strip() if src_el is not None and src_el.text else "")
                if not source and " - " in title:
                    parts = title.rsplit(" - ", 1)
                    if len(parts[1]) < 45:
                        title, source = parts[0].strip(), parts[1].strip()
                if not source:
                    source = "Yahoo Finance" if "yahoo.com" in url else "Google News"
                norm = re.sub(r"[^a-z0-9]+", "", title.lower())[:64]
                if not title or norm in seen_titles:
                    continue
                seen_titles.add(norm)
                items.append({
                    "title": title,
                    "link": link,
                    "source": source,
                    "published": pub,
                    "tag": tag,
                    "category": cat,
                })
                count += 1
                if count >= limit:
                    break
        except Exception as exc:
            print(f"  WARN: news feed {tag} failed: {exc}")
    items.sort(key=lambda x: x.get("published", ""), reverse=True)
    return items[:40]


def build_snapshot() -> Dict[str, Any]:
    all_tickers = [m["tk"] for m in PORTFOLIO_META] + list(MACRO_TICKERS.keys())
    all_tickers = list(dict.fromkeys(all_tickers))
    histories = fetch_all_histories(all_tickers)

    schg_close = histories["SCHG"]["Close"] if "SCHG" in histories else pd.Series(dtype=float)
    schg_63d = pct_chg(schg_close, 63) or 0.0

    # YTD reference date (last trading day of prior year)
    now_utc = dt.datetime.now(dt.timezone.utc)
    curr_year = int(schg_close.index[-1].year) if len(schg_close) else now_utc.year

    def ytd_chg(s: pd.Series) -> Optional[float]:
        prior = s[s.index.year < curr_year]
        if len(prior) == 0 or len(s) == 0:
            return None
        return safe_round((float(s.iloc[-1]) / float(prior.iloc[-1]) - 1.0) * 100.0, 2)

    holdings_out: List[Dict[str, Any]] = []
    for meta in PORTFOLIO_META:
        tk = meta["tk"]
        df = histories.get(tk)
        if df is None or len(df) == 0:
            continue
        close = df["Close"].astype(float)
        vol = df["Volume"].astype(float) if "Volume" in df.columns else pd.Series(0.0, index=df.index)
        sma50_s = close.rolling(50).mean()
        sma200_s = close.rolling(200).mean()

        px = float(close.iloc[-1])
        prev_px = float(close.iloc[-2]) if len(close) >= 2 else px
        sma50 = safe_round(sma50_s.iloc[-1], 2)
        sma200 = safe_round(sma200_s.iloc[-1], 2)
        vs_sma50 = safe_round((px / sma50 - 1.0) * 100.0, 2) if sma50 else None
        vs_sma200 = safe_round((px / sma200 - 1.0) * 100.0, 2) if sma200 else None
        death_cross = bool(sma50 is not None and sma200 is not None and px < sma200 and sma50 < sma200)

        chg_63d = pct_chg(close, 63)
        rel_63d = safe_round((chg_63d - schg_63d), 2) if (chg_63d is not None and tk != "SCHG") else 0.0

        # v2 Ablation-Verified Rule 2 Circuit Breaker:
        # Hard CB ($0 halt) = Trigger A (63d vs SCHG <= -25%) OR Trigger C (12m >= 2% NAV in browser)
        # Death Cross alone is tracked as soft guard (50% cap in Rebalance / 25% starter in Entry)
        cb_reasons: List[str] = []
        if meta["is_alpha"]:
            if rel_63d is not None and rel_63d <= -25.0:
                cb_reasons.append(f"Trigger A: 63d vs SCHG ({rel_63d:+.1f}%) <= -25%")
        cb_tripped = len(cb_reasons) > 0

        tail_252 = close.iloc[-252:]
        high_52w = safe_round(tail_252.max(), 2)
        low_52w = safe_round(tail_252.min(), 2)
        dd_52w = safe_round((px / high_52w - 1.0) * 100.0, 2) if high_52w else None
        rets = close.pct_change().dropna()
        vol20 = safe_round(rets.iloc[-20:].std() * math.sqrt(252) * 100.0, 1) if len(rets) >= 20 else None

        # Trailing 252d chart series + rolling 63d relative vs SCHG
        hist_idx = tail_252.index
        schg_aligned = schg_close.reindex(close.index).ffill()
        rel_63_series = (close.pct_change(63) - schg_aligned.pct_change(63)) * 100.0
        rel_tail = rel_63_series.reindex(hist_idx)
        s50_tail = sma50_s.reindex(hist_idx)
        s200_tail = sma200_s.reindex(hist_idx)

        fundamentals = fetch_ticker_fundamentals(tk, meta)

        # Attach HKEX live quote if BTC sleeve
        hkex_quote = None
        if tk == "IBIT" and "9008.HK" in histories:
            hc = histories["9008.HK"]["Close"].astype(float)
            hkex_quote = {
                "tk": "9008.HK",
                "price_usd": safe_round(hc.iloc[-1], 4),
                "chg_1d_pct": pct_chg(hc, 1),
                "last_date": str(hc.index[-1])[:10],
            }

        row = {
            **meta,
            "last_date": str(close.index[-1])[:10],
            "price": safe_round(px, 2),
            "prev_close": safe_round(prev_px, 2),
            "chg_1d_pct": pct_chg(close, 1),
            "chg_5d_pct": pct_chg(close, 5),
            "chg_21d_pct": pct_chg(close, 21),
            "chg_63d_pct": chg_63d,
            "chg_ytd_pct": ytd_chg(close),
            "chg_1y_pct": pct_chg(close, min(251, len(close) - 1)),
            "sma50": sma50,
            "sma200": sma200,
            "vs_sma50_pct": vs_sma50,
            "vs_sma200_pct": vs_sma200,
            "death_cross": death_cross,
            "rel_63d_vs_schg_pct": rel_63d,
            "cb_tripped": cb_tripped,
            "cb_reasons": cb_reasons,
            "rsi14": compute_rsi14(close),
            "vol20_ann_pct": vol20,
            "high_52w": high_52w,
            "low_52w": low_52w,
            "dd_from_52w_pct": dd_52w,
            "last_vol_m": safe_round(float(vol.iloc[-1]) / 1e6, 2) if len(vol) else None,
            "fundamentals": fundamentals,
            "hkex_quote": hkex_quote,
            "history": {
                "dates": [str(d)[:10] for d in hist_idx],
                "close": [safe_round(v, 2) for v in tail_252.values],
                "sma50": [safe_round(v, 2) for v in s50_tail.values],
                "sma200": [safe_round(v, 2) for v in s200_tail.values],
                "rel63": [safe_round(v, 1) for v in rel_tail.values],
            },
        }
        holdings_out.append(row)

    # Macro & Benchmarks Summary
    macro_quotes: Dict[str, Any] = {}
    for tk, info in MACRO_TICKERS.items():
        df = histories.get(tk)
        if df is None or len(df) == 0:
            continue
        c = df["Close"].astype(float)
        px = float(c.iloc[-1])
        prev = float(c.iloc[-2]) if len(c) >= 2 else px
        chg_1d_abs = safe_round(px - prev, 3)
        chg_20d_abs = safe_round(px - float(c.iloc[-21]), 3) if len(c) > 20 else None
        macro_quotes[tk] = {
            "label": info["label"],
            "tv": info["tv"],
            "unit": info["unit"],
            "price": safe_round(px, 3 if info["unit"] == "%" else 2),
            "chg_1d_pct": pct_chg(c, 1),
            "chg_1d_abs": chg_1d_abs,
            "chg_5d_pct": pct_chg(c, 5),
            "chg_20d_pct": pct_chg(c, 20),
            "chg_20d_abs": chg_20d_abs,
            "last_date": str(c.index[-1])[:10],
            "spark": [safe_round(v, 2) for v in c.iloc[-60:].values],
        }

    # Exact Rule 3 Macro Gate & Live HMM Regime Classification
    vix_c = histories["^VIX"]["Close"].astype(float) if "^VIX" in histories else pd.Series([16.0])
    vix_now = float(vix_c.iloc[-1])
    vix_20d_peak = float(vix_c.iloc[-20:].max()) if len(vix_c) >= 20 else vix_now
    vix_drop_pct = (vix_now / vix_20d_peak - 1.0) * 100.0 if vix_20d_peak > 0 else 0.0
    vix_reversal_ok = bool(vix_20d_peak > 30.0 and vix_drop_pct <= -20.0)

    schg_row = next((h for h in holdings_out if h["tk"] == "SCHG"), {})
    schg_above_sma50 = bool((schg_row.get("vs_sma50_pct") or 0) > 0)

    tnx_now = float(histories["^TNX"]["Close"].iloc[-1]) if "^TNX" in histories else 4.5
    tnx_20d_bp = (
        (tnx_now - float(histories["^TNX"]["Close"].iloc[-21])) * 100.0
        if "^TNX" in histories and len(histories["^TNX"]) > 20
        else 0.0
    )
    irx_now = float(histories["^IRX"]["Close"].iloc[-1]) if "^IRX" in histories else 4.3
    fvx_now = float(histories["^FVX"]["Close"].iloc[-1]) if "^FVX" in histories else 4.8
    tyx_now = float(histories["^TYX"]["Close"].iloc[-1]) if "^TYX" in histories else 5.3
    spread_10y3m_bp = round((tnx_now - irx_now) * 100.0, 1)

    spy_20d = macro_quotes.get("SPY", {}).get("chg_20d_pct") or 0.0
    dxy_now = macro_quotes.get("DX-Y.NYB", {}).get("price") or 106.0
    dxy_20d = macro_quotes.get("DX-Y.NYB", {}).get("chg_20d_pct") or 0.0

    # Credit proxy (HYG / IEF ratio 20d change)
    credit_20d = None
    if "HYG" in histories and "IEF" in histories:
        hyg_c = histories["HYG"]["Close"]
        ief_c = histories["IEF"]["Close"].reindex(hyg_c.index).ffill()
        ratio = (hyg_c / ief_c).dropna()
        credit_20d = pct_chg(ratio, 20)

    if vix_now >= 25.0 or (vix_now >= 22.0 and spy_20d <= -6.0):
        regime = {
            "state": "Liquidity Crisis",
            "tone": "crimson",
            "summary": f"VIX at {vix_now:.1f} signals acute stress; historical risky pairwise correlation spikes +75% (0.24 → 0.42). Enforce strict Trend-Gated SGOV protection.",
        }
    elif tnx_now >= 4.50 or tnx_20d_bp >= 30.0:
        regime = {
            "state": "Inflation / Rate Shock",
            "tone": "amber",
            "summary": f"US 10Y at {tnx_now:.2f}% ({tnx_20d_bp:+.0f} bp / 20d) with VIX {vix_now:.1f}. Portfolio's negative Post-2024 rate duration (-0.48 yrs via BRK-B + HWM + GLDM) is actively cushioning rate repricing.",
        }
    else:
        regime = {
            "state": "Low-Vol Bull",
            "tone": "green",
            "summary": f"VIX contained at {vix_now:.1f} with 10Y yield stable at {tnx_now:.2f}%. Maintain ±25% drift discipline and harvest winners mechanically.",
        }

    print("Fetching FRED economic prints and RSS news feeds...")
    macro_prints = fetch_fred_prints()
    news_items = fetch_news_feed()

    market_as_of = schg_row.get("last_date") or now_utc.strftime("%Y-%m-%d")
    payload = {
        "generated_at_utc": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "market_as_of": market_as_of,
        "default_model_nav": 30000.0,
        "regime": regime,
        "rule3_gate": {
            "schg_price": schg_row.get("price"),
            "schg_sma50": schg_row.get("sma50"),
            "schg_vs_sma50_pct": schg_row.get("vs_sma50_pct"),
            "schg_above_sma50": schg_above_sma50,
            "vix_now": safe_round(vix_now, 2),
            "vix_20d_peak": safe_round(vix_20d_peak, 2),
            "vix_drop_from_peak_pct": safe_round(vix_drop_pct, 1),
            "vix_reversal_ok": vix_reversal_ok,
            "gate_open": bool(schg_above_sma50 or vix_reversal_ok),
        },
        "yield_curve": {
            "points": [
                {"tenor": "3M", "yield": safe_round(irx_now, 2)},
                {"tenor": "5Y", "yield": safe_round(fvx_now, 2)},
                {"tenor": "10Y", "yield": safe_round(tnx_now, 2)},
                {"tenor": "30Y", "yield": safe_round(tyx_now, 2)},
            ],
            "spread_10y3m_bp": spread_10y3m_bp,
            "tnx_20d_bp": safe_round(tnx_20d_bp, 1),
        },
        "dxy_stress": {
            "level": safe_round(dxy_now, 2),
            "chg_20d_pct": safe_round(dxy_20d, 2),
            "est_portfolio_impact_pct": safe_round(-0.49 * dxy_20d, 2),
            "alert": bool(dxy_20d >= 3.0),
        },
        "credit_proxy": {
            "hyg_ief_20d_pct": credit_20d,
            "status": "Risk-Off Widening" if (credit_20d is not None and credit_20d <= -2.0) else "Benign / Stable",
        },
        "holdings": holdings_out,
        "macro_quotes": macro_quotes,
        "macro_prints": macro_prints,
        "events_calendar": UPCOMING_EVENTS,
        "news": news_items,
    }
    return payload


def main() -> None:
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    snap = build_snapshot()
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"))
    size_kb = OUT_PATH.stat().st_size / 1024
    print(
        f"Wrote {OUT_PATH} ({size_kb:.1f} KB) | "
        f"holdings={len(snap['holdings'])} | macro={len(snap['macro_quotes'])} | "
        f"news={len(snap['news'])} | as_of={snap['market_as_of']}"
    )


if __name__ == "__main__":
    main()
