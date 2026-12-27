import time
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.services.data_fetcher import _PERIOD_MAP
from app.services.estimation_engine import PriceEstimationEngine
from app.services.fundamental import FundamentalEngine
from app.services.http_client import TTLCache
from app.services.prediction_tracker import PredictionTracker
from app.services.risk_engine import RiskEngine
from app.services.suggestion_engine import SuggestionEngine
from app.services.technical import TechnicalEngine

client = TestClient(app)


def test_health_and_security_headers():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["app"] == "Alladin"
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"


def test_nifty50_endpoint():
    res = client.get("/api/nifty50")
    assert res.status_code == 200
    data = res.json()
    assert data["index"] == "NIFTY 50"
    assert data["total"] >= 50
    assert len(data["companies"]) == data["total"]
    assert len({c["symbol"] for c in data["companies"]}) == data["total"]


def test_search_endpoint():
    res = client.get("/api/search?q=TCS")
    assert res.status_code == 200
    symbols = [item["symbol"] for item in res.json()]
    assert "TCS.NS" in symbols


def test_invalid_ticker_and_period_rejected():
    res_sym = client.get("/api/stock/BAD%20TICKER!")
    assert res_sym.status_code == 422

    res_per = client.get("/api/stock/TCS.NS?period=99y")
    assert res_per.status_code == 422


def test_period_mapping():
    assert _PERIOD_MAP["1m"] == "1mo"
    assert _PERIOD_MAP["6m"] == "6mo"
    assert _PERIOD_MAP["1y"] == "1y"


def test_ttl_cache_lru_and_expiration():
    cache = TTLCache(default_ttl=1, max_items=2)
    cache.set("k1", "v1")
    cache.set("k2", "v2")
    assert cache.get("k1") == "v1"  # promotes k1, k2 is LRU
    cache.set("k3", "v3")          # evicts k2
    assert cache.get("k2") is None
    assert cache.get("k1") == "v1"
    time.sleep(1.05)
    assert cache.get("k1") is None


def test_estimation_and_suggestion_engines():
    dates = pd.date_range("2025-01-01", periods=60, freq="B")
    prices = 1000.0 + np.linspace(0, 80, 60) + np.sin(np.arange(60)) * 5.0
    df = pd.DataFrame({
        "date": [d.strftime("%Y-%m-%d") for d in dates],
        "open": prices - 2.0,
        "high": prices + 4.0,
        "low": prices - 4.0,
        "close": prices,
        "volume": np.full(60, 1500000),
    })
    metadata = {
        "symbol": "TCS.NS",
        "shortName": "Tata Consultancy",
        "sector": "Information Technology",
        "currency": "INR",
        "currentPrice": float(prices[-1]),
        "peRatio": 28.5,
        "priceToBook": 10.2,
        "debtToEquity": 8.4,
        "returnOnEquity": 48.2,
        "profitMargins": 19.5,
        "dividendYield": 2.1,
    }
    fundamentals = FundamentalEngine.evaluate_fundamentals(metadata)
    technicals = TechnicalEngine.calculate_indicators(df)
    risk = RiskEngine.calculate_risk_metrics(df)

    ml_mock = {
        "modelType": "Multi-Year Ridge Regression + Walk-Forward CV",
        "trainingYears": 5.0,
        "totalTradingDays": 1200,
        "trainingDateRange": "2021-01-01 to 2025-12-31",
        "avgDirectionalAccuracyPct": 61.5,
        "macroFeaturesUsed": ["Benchmark (^NSEI)", "Crude Oil (CL=F)"],
        "topLearnedDrivers": [{"feature": "50-SMA Distance", "importancePct": 25.0}],
        "horizons": {
            "1day": {"mlPredictedReturnPct": 0.4, "mlRawReturn": 0.004, "validationDirectionalAccuracyPct": 60.0},
            "1week": {"mlPredictedReturnPct": 1.2, "mlRawReturn": 0.012, "validationDirectionalAccuracyPct": 62.0},
            "1month": {"mlPredictedReturnPct": 3.5, "mlRawReturn": 0.035, "validationDirectionalAccuracyPct": 62.5},
        },
    }
    ext_mock = {
        "compositeExternalScore": 30.0,
        "overallSentiment": "BULLISH",
        "channels": {
            "news": {"score": 30, "sentiment": "BULLISH", "summary": "Positive earnings", "highlights": []},
            "experts": {"score": 40, "sentiment": "BULLISH", "summary": "Buy ratings", "highlights": []},
            "social": {"score": 20, "sentiment": "BULLISH", "summary": "Positive buzz", "highlights": []},
            "geopolitics": {"score": 10, "sentiment": "NEUTRAL", "summary": "Stable", "highlights": []},
        },
    }

    estimates = PriceEstimationEngine.calculate_estimates(
        current_price=float(prices[-1]),
        df_prices=df,
        technicals=technicals,
        risk=risk,
        fundamentals=fundamentals,
        ml_prediction=ml_mock,
        external_signals=ext_mock,
    )
    assert "1day" in estimates and "1week" in estimates and "1month" in estimates
    assert estimates["modelMeta"]["isMLTrained"] is True

    suggestion = SuggestionEngine.generate_suggestion(
        metadata=metadata,
        technicals=technicals,
        fundamentals=fundamentals,
        risk=risk,
        news=[{"title": "TCS wins $1B deal", "sentiment": "BULLISH"}],
        external_signals=ext_mock,
        ml_prediction=ml_mock,
    )
    assert suggestion["directionAction"] in {"RAISE", "FALL", "CONSOLIDATE"}
    assert len(suggestion["pillars"]) == 5


def test_prediction_tracker_record_evaluate_and_calibrate(tmp_path, monkeypatch):
    import app.services.prediction_tracker as pt_mod
    monkeypatch.setattr(pt_mod, "_DB_PATH", str(tmp_path / "test_predictions.db"))

    sample_estimates = {
        "1day": {
            "currentPrice": 100.0,
            "targetPrice": 102.0,
            "expectedReturnPct": 2.0,
            "directionalBias": "BULLISH",
            "mlReturnPct": 1.8,
            "externalShiftPct": 0.6,
            "statReturnPct": 0.5,
            "weightsLabel": "60/25/15",
        },
        "1week": {
            "currentPrice": 100.0,
            "targetPrice": 104.0,
            "expectedReturnPct": 4.0,
            "directionalBias": "BULLISH",
            "mlReturnPct": 3.5,
            "externalShiftPct": 1.5,
            "statReturnPct": -1.0,
            "weightsLabel": "60/25/15",
        },
        "1month": {
            "currentPrice": 100.0,
            "targetPrice": 106.0,
            "expectedReturnPct": 6.0,
            "directionalBias": "BULLISH",
            "mlReturnPct": 5.0,
            "externalShiftPct": 2.0,
            "statReturnPct": 1.0,
            "weightsLabel": "60/25/15",
        },
    }

    # Record 3 prior days + verify duplicate prevention on same day
    for dt in ("2026-12-01", "2026-12-02", "2026-12-03"):
        inserted = PredictionTracker.record_predictions("TEST.NS", sample_estimates, external_score=25.0, prediction_date=dt)
        assert inserted == 3
        dup = PredictionTracker.record_predictions("TEST.NS", sample_estimates, external_score=25.0, prediction_date=dt)
        assert dup == 0

    # Evaluate against simulated December daily closes through 2026-12-26
    dec_dates = pd.date_range("2026-12-01", "2026-12-26", freq="B")
    df_actual = pd.DataFrame({
        "date": [d.strftime("%Y-%m-%d") for d in dec_dates],
        "close": [100.0 + i * 0.5 for i in range(len(dec_dates))],
    })
    evaluated = PredictionTracker.evaluate_due_predictions("TEST.NS", df_actual)
    assert evaluated >= 6

    summary = PredictionTracker.get_symbol_summary("TEST.NS")
    assert summary["totalTracked"] == 9
    assert summary["evaluatedCount"] == evaluated
    assert summary["directionalAccuracyPct"] == 100.0
    assert summary["calibration"]["isCalibrated"] is True
    assert summary["calibration"]["scope"] == "TEST.NS Self-Learned"
