"""
Alladin External Signals Engine
Aggregates real-time non-price intelligence streams that impact future stock moves:
1. Corporate & Sector News
2. Expert / Brokerage Tweets, Ratings & Analyst Calls
3. Social Media & Retail Investor Sentiment (Stocktwits + Social/Reddit Buzz)
4. Geopolitics, Tariffs, Wars, Central Banks & Supply Chain Shocks
"""
import datetime
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List, Tuple

try:
    import curl_cffi.requests as requests
    _SESSION = requests.Session(
        verify=False,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        },
    )
except Exception:
    _SESSION = None

import httpx

from app.data.nifty50 import ALL_COMPANIES_MAP

_EXT_CACHE: Dict[str, Dict[str, Any]] = {}
EXT_CACHE_TTL = 240  # 4 minutes cache

BULLISH_WORDS = [
    "surge", "jump", "gain", "rally", "profit", "rise", "beat", "bull", "bullish",
    "growth", "record", "dividend", "order", "deal", "upgrade", "buy", "outperform",
    "overweight", "accumulate", "target hike", "raise target", "breakout", "partnership",
    "approval", "easing", "rate cut", "ceasefire", "stimulus", "expansion", "strong"
]

BEARISH_WORDS = [
    "fall", "drop", "slump", "plunge", "loss", "bear", "bearish", "crash", "decline",
    "probe", "cut", "warning", "concern", "downgrade", "sell", "underperform",
    "underweight", "reduce", "tariff", "sanction", "war", "conflict", "escalation",
    "lawsuit", "investigation", "inflation", "recession", "hike", "miss", "headwind",
    "blockade", "crisis", "delay", "weak"
]


def _http_get(url: str, timeout: float = 7.0) -> Tuple[int, str]:
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    }
    try:
        if _SESSION:
            resp = _SESSION.get(url, timeout=timeout, headers=headers)
            return resp.status_code, resp.text
        with httpx.Client(verify=False, timeout=timeout) as client:
            resp = client.get(url, headers=headers)
            return resp.status_code, resp.text
    except Exception:
        return 0, ""


def _score_headline(text: str) -> int:
    lower = text.lower()
    bull = sum(1 for w in BULLISH_WORDS if w in lower)
    bear = sum(1 for w in BEARISH_WORDS if w in lower)
    if bull > bear:
        return 1
    if bear > bull:
        return -1
    return 0


def _fetch_google_rss(query: str, is_india: bool, limit: int = 6) -> List[Dict[str, Any]]:
    hl = "en-IN" if is_india else "en-US"
    gl = "IN" if is_india else "US"
    ceid = "IN:en" if is_india else "US:en"
    encoded_q = query.replace(" ", "+")
    url = f"https://news.google.com/rss/search?q={encoded_q}&hl={hl}&gl={gl}&ceid={ceid}"

    status, text = _http_get(url, timeout=7.0)
    if status != 200 or not text:
        return []

    items_out: List[Dict[str, Any]] = []
    try:
        root = ET.fromstring(text)
        for item in root.findall(".//item")[:limit]:
            raw_title = item.find("title").text if item.find("title") is not None else ""
            link = item.find("link").text if item.find("link") is not None else "#"
            pub_date = item.find("pubDate").text if item.find("pubDate") is not None else ""
            src_el = item.find("source")
            source = src_el.text if src_el is not None else "Market Wire"

            clean_title = re.sub(r" - [^-]+$", "", raw_title).strip()
            if not clean_title:
                continue
            pol = _score_headline(clean_title)
            items_out.append({
                "title": clean_title,
                "source": source,
                "url": link,
                "publishedAt": pub_date[:16] if pub_date else "Recent",
                "sentiment": "BULLISH" if pol > 0 else "BEARISH" if pol < 0 else "NEUTRAL",
                "score": pol,
            })
    except Exception:
        pass
    return items_out


def _fetch_stocktwits(symbol: str) -> Dict[str, Any]:
    """Fetch native social trader stream and sentiment tags for US equities."""
    if symbol.endswith(".NS") or symbol.endswith(".BO") or symbol.startswith("^"):
        return {"items": [], "bullCount": 0, "bearCount": 0}
    url = f"https://api.stocktwits.com/api/2/streams/symbol/{symbol}.json"
    status, text = _http_get(url, timeout=6.0)
    if status != 200 or not text:
        return {"items": [], "bullCount": 0, "bearCount": 0}
    try:
        import json
        payload = json.loads(text)
        messages = payload.get("messages", [])[:15]
        bull = 0
        bear = 0
        items = []
        for msg in messages:
            body = (msg.get("body") or "").strip()
            if not body:
                continue
            ent = (msg.get("entities") or {}).get("sentiment") or {}
            basic = ent.get("basic")
            if basic == "Bullish":
                bull += 1
                sent = "BULLISH"
                pol = 1
            elif basic == "Bearish":
                bear += 1
                sent = "BEARISH"
                pol = -1
            else:
                pol = _score_headline(body)
                if pol > 0:
                    bull += 1
                    sent = "BULLISH"
                elif pol < 0:
                    bear += 1
                    sent = "BEARISH"
                else:
                    sent = "NEUTRAL"
            if len(items) < 4:
                user = (msg.get("user") or {}).get("username", "trader")
                items.append({
                    "title": f"@{user}: {body[:140]}{'...' if len(body) > 140 else ''}",
                    "source": "Stocktwits Social",
                    "url": "#",
                    "publishedAt": "Live Stream",
                    "sentiment": sent,
                    "score": pol,
                })
        return {"items": items, "bullCount": bull, "bearCount": bear}
    except Exception:
        return {"items": [], "bullCount": 0, "bearCount": 0}


def _aggregate_channel(items: List[Dict[str, Any]], fallback_title: str, source_label: str) -> Dict[str, Any]:
    if not items:
        return {
            "score": 0,
            "sentiment": "NEUTRAL",
            "articleCount": 0,
            "bullishCount": 0,
            "bearishCount": 0,
            "summary": f"No extreme {source_label.lower()} shock signals detected right now.",
            "highlights": [{"title": fallback_title, "source": source_label, "sentiment": "NEUTRAL", "url": "#"}],
        }
    bulls = sum(1 for x in items if x["score"] > 0)
    bears = sum(1 for x in items if x["score"] < 0)
    n = len(items)
    # Score scaled -100 to +100
    raw_score = int(round(((bulls - bears) / max(n, 1)) * 100))
    raw_score = max(-100, min(100, raw_score))
    sent = "BULLISH" if raw_score >= 15 else "BEARISH" if raw_score <= -15 else "NEUTRAL"
    summary = f"{bulls} bullish vs {bears} bearish signals across {n} recent {source_label.lower()} items."
    # Put representative matching-sentiment items first for clear UI display
    ordered = sorted(
        items,
        key=lambda x: x["score"] * (1 if raw_score >= 0 else -1),
        reverse=True,
    )
    return {
        "score": raw_score,
        "sentiment": sent,
        "articleCount": n,
        "bullishCount": bulls,
        "bearishCount": bears,
        "summary": summary,
        "highlights": ordered[:3],
    }


class ExternalSignalsEngine:
    @staticmethod
    def get_external_signals(
        symbol: str,
        company_name: str = "",
        sector: str = "",
        news_items: List[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Collect and score external non-price drivers:
        - Corporate & financial news
        - Expert tweets / brokerage / analyst calls
        - Social media & retail investor buzz
        - Geopolitics, tariffs, central bank & global risks
        """
        sym = symbol.strip().upper()
        now = datetime.datetime.now()
        if sym in _EXT_CACHE and (now - _EXT_CACHE[sym]["timestamp"]).total_seconds() < EXT_CACHE_TTL:
            return _EXT_CACHE[sym]["data"]

        is_india = sym.endswith(".NS") or sym.endswith(".BO")
        clean_sym = sym.replace(".NS", "").replace(".BO", "")
        mapped = ALL_COMPANIES_MAP.get(sym, {})
        exact_name = mapped.get("shortName") or mapped.get("name") or company_name or clean_sym
        # Use quoted phrase for multi-word names like "Tata Consultancy" or "HDFC Bank" instead of ambiguous first word "TATA"
        quoted_name = f'"{exact_name}"' if " " in exact_name else exact_name
        term = f"{clean_sym} OR {quoted_name}" if exact_name.upper() != clean_sym else clean_sym

        expert_query = f"({term}) AND (analyst OR brokerage OR expert OR tweet OR target price OR upgrade OR downgrade)"
        social_query = f"({term}) AND (social media OR Reddit OR X OR retail investors OR trader sentiment)"
        geo_query = (
            "(geopolitics OR tariff OR sanctions OR war OR crude oil OR RBI OR Federal Reserve) "
            "AND (stock market OR India OR global)"
            if is_india
            else "(geopolitics OR tariff OR sanctions OR war OR Federal Reserve OR Treasury yields) AND stock market"
        )

        with ThreadPoolExecutor(max_workers=4) as pool:
            f_expert = pool.submit(_fetch_google_rss, expert_query, is_india, 6)
            f_social_rss = pool.submit(_fetch_google_rss, social_query, is_india, 6)
            f_geo = pool.submit(_fetch_google_rss, geo_query, is_india, 6)
            f_stocktwits = pool.submit(_fetch_stocktwits, sym)

            expert_items = f_expert.result()
            social_rss_items = f_social_rss.result()
            geo_items = f_geo.result()
            st_res = f_stocktwits.result()

        # Combine Stocktwits + Social RSS
        social_combined = st_res["items"] + social_rss_items

        # News channel from NewsEngine items if provided
        formatted_news = []
        for n in (news_items or [])[:8]:
            s = n.get("sentiment", "NEUTRAL")
            pol = 1 if s == "BULLISH" else -1 if s == "BEARISH" else 0
            formatted_news.append({
                "title": n.get("title", ""),
                "source": n.get("source", "News"),
                "url": n.get("url", "#"),
                "publishedAt": n.get("publishedAt", "Recent"),
                "sentiment": s,
                "score": pol,
            })

        news_ch = _aggregate_channel(
            formatted_news,
            f"Monitoring live corporate disclosures for {company_name or sym}.",
            "Corporate News",
        )
        expert_ch = _aggregate_channel(
            expert_items,
            f"Brokerage & analyst commentary balanced for {clean_sym}.",
            "Expert & Analyst Commentary",
        )
        social_ch = _aggregate_channel(
            social_combined,
            f"Retail & social chatter steady around {clean_sym}.",
            "Social Media & Retail Buzz",
        )
        geo_ch = _aggregate_channel(
            geo_items,
            "Global geopolitical & monetary policy environment under watch.",
            "Geopolitics & Macro Policy",
        )

        # Weighted External Score (-100 to +100)
        # Weights: News 30%, Experts/Tweets 30%, Geopolitics 25%, Social Media 15%
        composite_external = round(
            news_ch["score"] * 0.30
            + expert_ch["score"] * 0.30
            + geo_ch["score"] * 0.25
            + social_ch["score"] * 0.15,
            1,
        )
        overall_sentiment = (
            "BULLISH" if composite_external >= 15 else "BEARISH" if composite_external <= -15 else "NEUTRAL"
        )

        result = {
            "symbol": sym,
            "compositeExternalScore": composite_external,
            "overallSentiment": overall_sentiment,
            "channels": {
                "news": news_ch,
                "experts": expert_ch,
                "social": social_ch,
                "geopolitics": geo_ch,
            },
            "updatedAt": now.strftime("%H:%M:%S"),
        }

        _EXT_CACHE[sym] = {"timestamp": now, "data": result}
        return result
