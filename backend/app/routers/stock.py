import asyncio
import re
from typing import Dict, Any, List
import anyio
from fastapi import APIRouter, HTTPException, Query

from app.services.data_fetcher import DataFetcher
from app.services.fundamental import FundamentalEngine
from app.services.technical import TechnicalEngine
from app.services.risk_engine import RiskEngine
from app.services.estimation_engine import PriceEstimationEngine
from app.services.ai_synthesizer import AISynthesizer
from app.services.news_engine import NewsEngine
from app.services.suggestion_engine import SuggestionEngine
from app.services.external_signals import ExternalSignalsEngine
from app.services.ml_predictor import HistoricalMLPredictor
from app.services.prediction_tracker import PredictionTracker
from app.data.nifty50 import NIFTY_50_COMPANIES, US_POPULAR_COMPANIES

router = APIRouter(prefix="/api", tags=["Stock Analytics"])

POPULAR_STOCKS = NIFTY_50_COMPANIES + US_POPULAR_COMPANIES

_VALID_SYMBOL_RE = re.compile(r"^[A-Z0-9.\-^=]{1,20}$")
_VALID_PERIODS = {"1d", "5d", "1m", "1mo", "3m", "3mo", "6m", "6mo", "1y", "2y", "5y"}
_VALID_INTERVALS = {"1m", "2m", "5m", "15m", "30m", "60m", "90m", "1d", "5d", "1wk", "1mo"}


def _validate_symbol(symbol: str) -> str:
    sym = symbol.strip().upper()
    if not _VALID_SYMBOL_RE.match(sym):
        raise HTTPException(status_code=422, detail=f"Invalid ticker symbol '{symbol}'.")
    return sym


def _validate_period(period: str) -> str:
    p = period.strip().lower()
    if p not in _VALID_PERIODS:
        raise HTTPException(status_code=422, detail=f"Unsupported period '{period}'.")
    return p


async def _compute_stock_analytics(sym_upper: str, period: str) -> Dict[str, Any]:
    """
    Shared non-blocking pipeline: fetches base market data on a worker thread,
    then runs Risk, News, and 5Y ML Training concurrently before building Estimates.
    """
    data = await anyio.to_thread.run_sync(DataFetcher.get_stock_data, sym_upper, period)
    metadata = data["metadata"]
    df_prices = data["df_prices"]
    current_price = metadata["currentPrice"]
    short_name = metadata.get("shortName", sym_upper)
    sector = metadata.get("sector", "")
    benchmark_symbol = "^NSEI" if sym_upper.endswith(".NS") or sym_upper.endswith(".BO") else "^GSPC"

    fundamentals = FundamentalEngine.evaluate_fundamentals(metadata)
    technicals = TechnicalEngine.calculate_indicators(df_prices)

    risk, news, ml_prediction = await asyncio.gather(
        anyio.to_thread.run_sync(RiskEngine.calculate_risk_metrics, df_prices, benchmark_symbol),
        anyio.to_thread.run_sync(NewsEngine.get_stock_news, sym_upper, short_name),
        anyio.to_thread.run_sync(HistoricalMLPredictor.train_and_predict, sym_upper, current_price),
    )

    # Evaluate any overdue pending predictions against daily market history before calibrating
    eval_df = df_prices
    if period == "1d":
        try:
            daily_data = await anyio.to_thread.run_sync(DataFetcher.get_stock_data, sym_upper, "1mo")
            eval_df = daily_data["df_prices"]
        except Exception:
            eval_df = df_prices
    await anyio.to_thread.run_sync(PredictionTracker.evaluate_due_predictions, sym_upper, eval_df)
    calibration = await anyio.to_thread.run_sync(PredictionTracker.get_calibration_profile, sym_upper)

    external_signals = await anyio.to_thread.run_sync(
        ExternalSignalsEngine.get_external_signals,
        sym_upper,
        short_name,
        sector,
        news,
    )

    estimates = PriceEstimationEngine.calculate_estimates(
        current_price=current_price,
        df_prices=df_prices,
        technicals=technicals,
        risk=risk,
        fundamentals=fundamentals,
        beta=risk.get("beta", 1.0),
        ml_prediction=ml_prediction,
        external_signals=external_signals,
        calibration=calibration,
    )

    ext_score = float(external_signals.get("compositeExternalScore", 0.0))
    await anyio.to_thread.run_sync(PredictionTracker.record_predictions, sym_upper, estimates, ext_score)
    self_analysis = await anyio.to_thread.run_sync(PredictionTracker.get_symbol_summary, sym_upper)

    return {
        "metadata": metadata,
        "fundamentals": fundamentals,
        "technicals": technicals,
        "risk": risk,
        "news": news,
        "ml_prediction": ml_prediction,
        "external_signals": external_signals,
        "estimates": estimates,
        "selfAnalysis": self_analysis,
    }


@router.get("/nifty50")
async def get_nifty50_companies(sector: str = Query("", min_length=0)) -> Dict[str, Any]:
    """
    Fetch all constituent companies of the Nifty 50 Index grouped by sector.
    """
    companies = NIFTY_50_COMPANIES
    if sector.strip():
        sec = sector.strip().lower()
        companies = [c for c in companies if sec in c["sector"].lower()]

    sectors = sorted(list(set(c["sector"] for c in NIFTY_50_COMPANIES)))
    return {
        "index": "NIFTY 50",
        "total": len(companies),
        "sectors": sectors,
        "companies": companies,
    }


@router.get("/stock/{symbol}")
async def get_stock_overview(symbol: str, period: str = "1y") -> Dict[str, Any]:
    """
    Fetch comprehensive analytics (Metadata, Fundamentals, Technicals, Risk,
    5Y ML + External Price Estimates, Live News, Suggestion Box, and AI Digest).
    """
    sym_upper = _validate_symbol(symbol)
    period = _validate_period(period)
    try:
        bundle = await _compute_stock_analytics(sym_upper, period)
        metadata = bundle["metadata"]
        fundamentals = bundle["fundamentals"]
        technicals = bundle["technicals"]
        risk = bundle["risk"]
        news = bundle["news"]
        estimates = bundle["estimates"]

        suggestion, ai_report = await asyncio.gather(
            anyio.to_thread.run_sync(
                SuggestionEngine.generate_suggestion,
                metadata,
                technicals,
                fundamentals,
                risk,
                news,
                bundle["external_signals"],
                bundle["ml_prediction"],
            ),
            AISynthesizer.generate_research_report(
                metadata, fundamentals, technicals, risk, estimates=estimates
            ),
        )

        return {
            "symbol": metadata["symbol"],
            "metadata": metadata,
            "fundamentals": fundamentals,
            "technicals": {
                "overallSignal": technicals["overallSignal"],
                "rsi": technicals["rsi"],
                "rsiStatus": technicals["rsiStatus"],
                "sma20": technicals["sma20"],
                "sma50": technicals["sma50"],
                "sma200": technicals["sma200"],
                "macd": technicals["macd"],
                "macdStatus": technicals["macdStatus"],
            },
            "risk": risk,
            "priceEstimates": estimates,
            "news": news,
            "suggestion": suggestion,
            "aiReport": ai_report,
            "selfAnalysis": bundle["selfAnalysis"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/predictions/tracker/{symbol}")
async def get_prediction_tracker(symbol: str) -> Dict[str, Any]:
    """
    Fetch recorded predictions, evaluated accuracy stats, and adaptive calibration weights for a symbol.
    """
    sym_upper = _validate_symbol(symbol)
    try:
        return await anyio.to_thread.run_sync(PredictionTracker.get_symbol_summary, sym_upper)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/predictions/evaluate")
async def evaluate_due_predictions_endpoint(symbol: str = Query(..., min_length=1)) -> Dict[str, Any]:
    """
    Re-evaluate any overdue PENDING predictions for `symbol` against latest daily market closes
    and return updated self-analysis accuracy & calibration metrics.
    """
    sym_upper = _validate_symbol(symbol)
    try:
        daily_data = await anyio.to_thread.run_sync(DataFetcher.get_stock_data, sym_upper, "1mo")
        newly_evaluated = await anyio.to_thread.run_sync(
            PredictionTracker.evaluate_due_predictions, sym_upper, daily_data["df_prices"]
        )
        summary = await anyio.to_thread.run_sync(PredictionTracker.get_symbol_summary, sym_upper)
        summary["newlyEvaluated"] = newly_evaluated
        return summary
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stock/{symbol}/live")
async def get_stock_live(symbol: str) -> Dict[str, Any]:
    """
    Real-time live telemetry endpoint for continuous monitoring updates.
    """
    sym_upper = _validate_symbol(symbol)
    try:
        return await anyio.to_thread.run_sync(DataFetcher.get_live_quote, sym_upper)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stock/{symbol}/news")
async def get_stock_news_feed(symbol: str) -> List[Dict[str, Any]]:
    """
    Dedicated endpoint for real-time market news and situation impact feed.
    """
    sym_upper = _validate_symbol(symbol)
    try:
        data = await anyio.to_thread.run_sync(DataFetcher.get_stock_data, sym_upper, "5d")
        company_name = data.get("metadata", {}).get("shortName", sym_upper)
        return await anyio.to_thread.run_sync(NewsEngine.get_stock_news, sym_upper, company_name)
    except Exception:
        return await anyio.to_thread.run_sync(NewsEngine.get_stock_news, sym_upper, sym_upper)


@router.get("/stock/{symbol}/history")
async def get_stock_history(symbol: str, period: str = "1y", interval: str = "1d") -> Dict[str, Any]:
    """
    Fetch historical OHLCV chart bars and indicator series for plotting.
    """
    sym_upper = _validate_symbol(symbol)
    period = _validate_period(period)
    if interval not in _VALID_INTERVALS:
        raise HTTPException(status_code=422, detail=f"Unsupported interval '{interval}'.")
    if period == "1d" and interval == "1d":
        interval = "5m"
    try:
        data = await anyio.to_thread.run_sync(DataFetcher.get_stock_data, sym_upper, period, interval)
        df_prices = data["df_prices"]
        technicals = await anyio.to_thread.run_sync(TechnicalEngine.calculate_indicators, df_prices)

        return {
            "symbol": sym_upper,
            "history": data["history"],
            "chartSeries": technicals.get("chartSeries", []),
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stock/{symbol}/estimates")
async def get_stock_estimates(symbol: str, period: str = "1y") -> Dict[str, Any]:
    """
    Dedicated endpoint for 1-Day, 1-Week, and 1-Month ML + external price estimations.
    """
    sym_upper = _validate_symbol(symbol)
    period = _validate_period(period)
    try:
        bundle = await _compute_stock_analytics(sym_upper, period)
        return {
            "symbol": sym_upper,
            "currentPrice": bundle["metadata"]["currentPrice"],
            "estimates": bundle["estimates"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/stock/{symbol}/analysis")
async def get_stock_analysis(symbol: str, period: str = "1y") -> Dict[str, Any]:
    """
    Generate SEBI-compliant AI stock research digest incorporating price estimates.
    """
    sym_upper = _validate_symbol(symbol)
    period = _validate_period(period)
    try:
        bundle = await _compute_stock_analytics(sym_upper, period)
        return await AISynthesizer.generate_research_report(
            bundle["metadata"],
            bundle["fundamentals"],
            bundle["technicals"],
            bundle["risk"],
            estimates=bundle["estimates"],
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/search")
async def search_tickers(q: str = Query("", min_length=0, max_length=60)) -> List[Dict[str, Any]]:
    """
    Search stock tickers by symbol, company name, short name, or sector across all Nifty 50 and global stocks.
    """
    query = q.strip().upper()
    if not query:
        return POPULAR_STOCKS

    matches = [
        item for item in POPULAR_STOCKS
        if query in item["symbol"].upper()
        or query in item["name"].upper()
        or query in item.get("shortName", "").upper()
        or query in item["sector"].upper()
    ]

    if not matches and _VALID_SYMBOL_RE.match(query):
        country = "India" if query.endswith(".NS") or query.endswith(".BO") else "US"
        matches.append({
            "symbol": query,
            "name": f"Ticker ({query})",
            "shortName": query,
            "country": country,
            "sector": "Market Security",
        })

    return matches[:25]


@router.get("/market/overview")
async def get_market_overview() -> Dict[str, Any]:
    """
    Fetch market benchmark index statuses (Nifty 50 and S&P 500) concurrently.
    """
    indices = [("NIFTY50", "^NSEI", "Nifty 50"), ("SP500", "^GSPC", "S&P 500")]

    async def _fetch_idx(key: str, sym: str, label: str):
        try:
            data = await anyio.to_thread.run_sync(DataFetcher.get_stock_data, sym, "5d")
            meta = data["metadata"]
            return key, {
                "symbol": sym,
                "name": label,
                "price": meta["currentPrice"],
                "change": meta["priceChange"],
                "changePct": meta["priceChangePct"],
            }
        except Exception:
            return key, {"symbol": sym, "name": label, "price": 0.0, "change": 0.0, "changePct": 0.0}

    pairs = await asyncio.gather(*[_fetch_idx(k, s, l) for k, s, l in indices])
    return dict(pairs)
