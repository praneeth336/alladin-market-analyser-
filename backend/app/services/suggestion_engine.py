"""
Alladin AI Suggestion Engine
Synthesizes technical indicators, fundamentals, risk metrics, price estimates,
and news sentiment to generate a holistic BUY / HOLD / SELL suggestion with
confidence score and key reasoning factors.
"""
import numpy as np
from typing import Dict, Any, List


class SuggestionEngine:

    @staticmethod
    def generate_suggestion(
        metadata: Dict[str, Any],
        technicals: Dict[str, Any],
        fundamentals: Dict[str, Any],
        risk: Dict[str, Any],
        estimates: Dict[str, Any],
        news: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Score each signal domain and produce a final directional suggestion:
        BUY / HOLD / SELL with confidence, key reasons, and risk warnings.
        """
        scores = []            # list of (score -100..+100, weight, label, detail, sentiment)
        warnings = []
        catalysts = []

        current_price = float(metadata.get("currentPrice", 0) or 0)
        currency = metadata.get("currency", "INR")
        currency_sym = "₹" if currency == "INR" else "$"

        # ───────────────────────────────────────────────
        # 1. TECHNICAL SIGNAL  (weight 30%)
        # ───────────────────────────────────────────────
        tech_signal = technicals.get("overallSignal", "NEUTRAL")
        rsi = float(technicals.get("rsi", 50) or 50)
        macd_status = technicals.get("macdStatus", "")
        sma50 = float(technicals.get("sma50", current_price) or current_price)
        sma200 = float(technicals.get("sma200", current_price) or current_price)

        tech_score = 0
        if tech_signal == "BULLISH":
            tech_score = 70
        elif tech_signal == "BEARISH":
            tech_score = -70
        else:
            tech_score = 0

        # RSI modifier
        if rsi < 30:
            tech_score += 25
            catalysts.append(f"RSI at {round(rsi, 1)} — deeply oversold, historically precedes a bounce")
        elif rsi > 70:
            tech_score -= 25
            warnings.append(f"RSI at {round(rsi, 1)} — overbought territory, elevated pullback risk")

        # MACD modifier
        if "Bullish" in macd_status:
            tech_score += 15
            catalysts.append("MACD bullish crossover — positive momentum building")
        elif "Bearish" in macd_status:
            tech_score -= 15
            warnings.append("MACD bearish crossover — downward momentum signal")

        # Golden / Death cross
        if sma50 > sma200 and current_price > sma50:
            tech_score += 10
            catalysts.append(f"Golden Cross — 50-SMA ({currency_sym}{round(sma50,0)}) above 200-SMA ({currency_sym}{round(sma200,0)})")
        elif sma50 < sma200:
            tech_score -= 10
            warnings.append(f"Death Cross — 50-SMA below 200-SMA, bearish structural trend")

        tech_score = max(-100, min(100, tech_score))
        scores.append((tech_score, 0.30, "Technical Analysis", f"Overall signal: {tech_signal}, RSI: {round(rsi,1)}"))

        # ───────────────────────────────────────────────
        # 2. FUNDAMENTAL HEALTH  (weight 25%)
        # ───────────────────────────────────────────────
        health = int(fundamentals.get("overallHealthScore", 50) or 50)
        valuation = fundamentals.get("valuationStatus", "Fairly Valued")
        pe = metadata.get("peRatio")

        # Map 0-100 health score → -100..+100 signal scale
        fund_score = (health - 50) * 2
        fund_detail = f"Health score {health}/100 — {valuation}"

        if pe and pe < 15:
            fund_score += 20
            catalysts.append(f"P/E ratio of {round(pe,1)} — trading at a discount to sector peers")
        elif pe and pe > 60:
            fund_score -= 20
            warnings.append(f"High P/E ratio of {round(pe,1)} — price already reflects rich growth expectations")

        fund_score = max(-100, min(100, fund_score))
        scores.append((fund_score, 0.25, "Fundamental Health", fund_detail))

        # ───────────────────────────────────────────────
        # 3. PRICE ESTIMATE BIAS  (weight 25%)
        # ───────────────────────────────────────────────
        est_scores = []
        est_detail_parts = []
        for key, weight in [("1day", 0.3), ("1week", 0.3), ("1month", 0.4)]:
            e = estimates.get(key, {})
            ret_pct = float(e.get("expectedReturnPct", 0) or 0)
            bias = e.get("directionalBias", "NEUTRAL")
            # Map return % to score (cap at ±15% → ±100)
            s = max(-100, min(100, (ret_pct / 15) * 100))
            est_scores.append(s * weight)
            est_detail_parts.append(f"{key}: {'+' if ret_pct >= 0 else ''}{round(ret_pct,1)}%")

        estimate_score = sum(est_scores) / (0.3 + 0.3 + 0.4)
        estimate_score = max(-100, min(100, estimate_score))

        if estimate_score > 20:
            catalysts.append(f"Multi-horizon estimates point upward — {', '.join(est_detail_parts)}")
        elif estimate_score < -20:
            warnings.append(f"Multi-horizon estimates point downward — {', '.join(est_detail_parts)}")

        scores.append((estimate_score, 0.25, "Price Estimate Models", ", ".join(est_detail_parts)))

        # ───────────────────────────────────────────────
        # 4. RISK PROFILE  (weight 10%)
        # ───────────────────────────────────────────────
        risk_level = risk.get("riskLevel", "MODERATE")
        volatility = float(risk.get("volatilityPct", 20) or 20)
        sharpe = float(risk.get("sharpeRatio", 0) or 0)
        max_dd = float(risk.get("maxDrawdownPct", 10) or 10)

        if risk_level == "LOW":
            risk_score = 30
        elif risk_level == "MODERATE":
            risk_score = 0
        else:
            risk_score = -30

        if sharpe > 1.5:
            risk_score += 25
            catalysts.append(f"Strong Sharpe ratio of {sharpe} — excellent risk-adjusted returns")
        elif sharpe < 0:
            risk_score -= 25
            warnings.append(f"Negative Sharpe ratio ({sharpe}) — returns below risk-free rate")

        if max_dd > 35:
            risk_score -= 15
            warnings.append(f"Max drawdown of {round(max_dd,1)}% — historically high peak-to-trough loss")

        risk_score = max(-100, min(100, risk_score))
        scores.append((risk_score, 0.10, "Risk Profile", f"Level: {risk_level}, Volatility: {round(volatility,1)}%, Sharpe: {sharpe}"))

        # ───────────────────────────────────────────────
        # 5. NEWS SENTIMENT  (weight 10%)
        # ───────────────────────────────────────────────
        pos_news = sum(1 for n in news if n.get("impact") == "Positive")
        neg_news = sum(1 for n in news if n.get("impact") == "Negative")
        total_news = len(news)
        if total_news > 0:
            sentiment_ratio = (pos_news - neg_news) / total_news
            news_score = max(-100, min(100, sentiment_ratio * 100))
        else:
            news_score = 0

        news_detail = f"{pos_news} positive, {neg_news} negative out of {total_news} articles"
        if news_score > 30:
            catalysts.append(f"News sentiment is favorable — {pos_news}/{total_news} positive articles")
        elif news_score < -30:
            warnings.append(f"News sentiment is negative — {neg_news}/{total_news} negative articles signal headwinds")

        scores.append((news_score, 0.10, "News Sentiment", news_detail))

        # ───────────────────────────────────────────────
        # COMPOSITE WEIGHTED SCORE
        # ───────────────────────────────────────────────
        weighted_total = sum(s * w for s, w, *_ in scores)
        total_weight = sum(w for _, w, *_ in scores)
        composite = weighted_total / total_weight if total_weight else 0

        # Confidence = abs(composite) normalized to 0–100 with a floor
        confidence_raw = abs(composite)
        # 0–25 → "Low", 25–55 → "Moderate", 55–80 → "High", 80+ → "Very High"
        if confidence_raw < 20:
            confidence_label = "Low"
            confidence_pct = round(40 + confidence_raw * 0.5, 0)
        elif confidence_raw < 45:
            confidence_label = "Moderate"
            confidence_pct = round(50 + confidence_raw * 0.4, 0)
        elif confidence_raw < 70:
            confidence_label = "High"
            confidence_pct = round(60 + confidence_raw * 0.35, 0)
        else:
            confidence_label = "Very High"
            confidence_pct = round(min(97, 65 + confidence_raw * 0.4), 0)

        # Direction
        if composite >= 25:
            direction = "BUY"
            direction_color = "emerald"
            direction_icon = "TrendingUp"
            verdict = "The composite signal analysis indicates bullish momentum with favorable conditions for price appreciation."
        elif composite <= -25:
            direction = "SELL"
            direction_color = "rose"
            direction_icon = "TrendingDown"
            verdict = "Multiple indicators signal heightened downward pressure. Risk of further correction is elevated."
        else:
            direction = "HOLD"
            direction_color = "amber"
            direction_icon = "Minus"
            verdict = "Mixed signals across technical, fundamental, and macro dimensions suggest a wait-and-watch stance."

        # Strength label
        abs_comp = abs(composite)
        if abs_comp < 20:
            strength = "Weak"
        elif abs_comp < 45:
            strength = "Moderate"
        elif abs_comp < 70:
            strength = "Strong"
        else:
            strength = "Very Strong"

        # Build signal breakdown list for the UI
        signal_breakdown = []
        for s, w, label, detail, *_ in scores:
            if s >= 20:
                sig = "BULLISH"
            elif s <= -20:
                sig = "BEARISH"
            else:
                sig = "NEUTRAL"
            signal_breakdown.append({
                "domain": label,
                "signal": sig,
                "score": round(s, 1),
                "weight": int(w * 100),
                "detail": detail
            })

        # Target price from 1-month estimate
        target_1m = estimates.get("1month", {}).get("targetPrice", current_price)
        potential_pct = round(((float(target_1m) - current_price) / current_price) * 100, 2) if current_price else 0

        return {
            "direction": direction,            # BUY | HOLD | SELL
            "strength": strength,              # Weak | Moderate | Strong | Very Strong
            "directionColor": direction_color,
            "directionIcon": direction_icon,
            "compositeScore": round(composite, 1),   # -100 to +100
            "confidenceLabel": confidence_label,
            "confidencePct": int(confidence_pct),
            "verdict": verdict,
            "targetPrice": float(target_1m),
            "potentialPct": potential_pct,
            "currency": currency,
            "currencySymbol": currency_sym,
            "signalBreakdown": signal_breakdown,
            "catalysts": catalysts[:4],         # top-4 bullish reasons
            "warnings": warnings[:4],           # top-4 risk warnings
            "disclaimer": (
                "This AI-generated suggestion is for informational purposes only. "
                "It does not constitute financial advice. Please consult a SEBI-registered "
                "investment advisor before making investment decisions."
            )
        }
