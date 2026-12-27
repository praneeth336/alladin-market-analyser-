"""
Alladin Self-Analysis & Prediction Ledger Engine
Persists daily multi-horizon predictions (1-Day, 1-Week, 1-Month) in SQLite,
automatically compares overdue predictions against actual market closes, computes
directional accuracy & error metrics, and adaptively calibrates future weights
(5Y ML vs External Signals vs Momentum) and systematic bias correction.
"""
import datetime
import os
import sqlite3
import threading
from typing import Any, Dict, List, Optional

import pandas as pd

_DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "predictions.db")
)
_DB_LOCK = threading.Lock()

DEFAULT_WEIGHTS = {"ml": 0.60, "external": 0.25, "stat": 0.15}


def _add_trading_days(start_date: datetime.date, trading_days: int) -> datetime.date:
    """Advance calendar date by N weekday trading sessions."""
    cur = start_date
    added = 0
    while added < trading_days:
        cur += datetime.timedelta(days=1)
        if cur.weekday() < 5:
            added += 1
    return cur


class PredictionTracker:

    @staticmethod
    def _connect() -> sqlite3.Connection:
        os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)
        conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def init_db() -> None:
        with _DB_LOCK:
            with PredictionTracker._connect() as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS predictions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        symbol TEXT NOT NULL,
                        prediction_date TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        horizon TEXT NOT NULL,
                        horizon_days INTEGER NOT NULL,
                        target_eval_date TEXT NOT NULL,
                        base_price REAL NOT NULL,
                        predicted_price REAL NOT NULL,
                        predicted_return_pct REAL NOT NULL,
                        predicted_direction TEXT NOT NULL,
                        ml_return_pct REAL,
                        external_shift_pct REAL,
                        stat_return_pct REAL,
                        external_score REAL,
                        weights_used TEXT,
                        status TEXT NOT NULL DEFAULT 'PENDING',
                        actual_price REAL,
                        actual_return_pct REAL,
                        actual_direction TEXT,
                        direction_correct INTEGER,
                        abs_error_pct REAL,
                        signed_bias_pct REAL,
                        evaluated_at TEXT,
                        UNIQUE(symbol, prediction_date, horizon)
                    )
                    """
                )
                conn.commit()

    @staticmethod
    def record_predictions(
        symbol: str,
        estimates: Dict[str, Any],
        external_score: float = 0.0,
        prediction_date: Optional[str] = None,
    ) -> int:
        """
        Record today's 1-day, 1-week, and 1-month predictions once per (symbol, date, horizon).
        Preserves the initial daily snapshot if already recorded today so intraday polling
        does not overwrite the baseline forecast being evaluated later.
        """
        PredictionTracker.init_db()
        sym = symbol.strip().upper()
        today_dt = (
            datetime.datetime.strptime(prediction_date, "%Y-%m-%d").date()
            if prediction_date
            else datetime.date.today()
        )
        pred_date_str = today_dt.strftime("%Y-%m-%d")
        now_iso = datetime.datetime.now().isoformat(timespec="seconds")

        horizon_days_map = {"1day": 1, "1week": 5, "1month": 21}
        inserted = 0

        with _DB_LOCK:
            with PredictionTracker._connect() as conn:
                for h_key, h_days in horizon_days_map.items():
                    h_data = estimates.get(h_key)
                    if not h_data or not h_data.get("targetPrice"):
                        continue

                    target_dt = _add_trading_days(today_dt, h_days).strftime("%Y-%m-%d")
                    weights_label = h_data.get("weightsLabel", "60/25/15")

                    cur = conn.execute(
                        """
                        INSERT OR IGNORE INTO predictions (
                            symbol, prediction_date, created_at, horizon, horizon_days,
                            target_eval_date, base_price, predicted_price, predicted_return_pct,
                            predicted_direction, ml_return_pct, external_shift_pct, stat_return_pct,
                            external_score, weights_used, status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PENDING')
                        """,
                        (
                            sym,
                            pred_date_str,
                            now_iso,
                            h_key,
                            h_days,
                            target_dt,
                            float(h_data["currentPrice"]),
                            float(h_data["targetPrice"]),
                            float(h_data["expectedReturnPct"]),
                            str(h_data["directionalBias"]),
                            h_data.get("mlReturnPct"),
                            h_data.get("externalShiftPct"),
                            h_data.get("statReturnPct"),
                            round(float(external_score), 1),
                            weights_label,
                        ),
                    )
                    inserted += cur.rowcount
                conn.commit()
        return inserted

    @staticmethod
    def evaluate_due_predictions(
        symbol: str,
        df_daily: pd.DataFrame,
        as_of_date: Optional[str] = None,
    ) -> int:
        """
        Compare any PENDING predictions for `symbol` whose `target_eval_date` <= today
        against actual market closing prices from `df_daily`.
        """
        PredictionTracker.init_db()
        if df_daily is None or df_daily.empty or "date" not in df_daily.columns:
            return 0

        # Ensure daily YYYY-MM-DD bars (skip intraday HH:MM timestamps)
        daily_rows = [
            (str(r["date"]), float(r["close"]))
            for _, r in df_daily.iterrows()
            if len(str(r["date"])) == 10 and pd.notna(r["close"])
        ]
        if not daily_rows:
            return 0

        daily_rows.sort(key=lambda x: x[0])
        latest_market_date = daily_rows[-1][0]
        eval_cutoff = as_of_date or latest_market_date
        now_iso = datetime.datetime.now().isoformat(timespec="seconds")
        sym = symbol.strip().upper()
        evaluated_count = 0

        with _DB_LOCK:
            with PredictionTracker._connect() as conn:
                pending = conn.execute(
                    """
                    SELECT * FROM predictions
                    WHERE symbol = ? AND status = 'PENDING' AND target_eval_date <= ?
                    """,
                    (sym, eval_cutoff),
                ).fetchall()

                for row in pending:
                    target_dt = row["target_eval_date"]
                    # Find first actual trading bar on or after target_eval_date
                    matched = next((p for d, p in daily_rows if d >= target_dt), None)
                    if matched is None:
                        continue

                    base_price = float(row["base_price"])
                    if base_price <= 0:
                        continue

                    actual_ret_pct = round(((matched - base_price) / base_price) * 100.0, 2)
                    pred_ret_pct = float(row["predicted_return_pct"])

                    actual_dir = (
                        "BULLISH"
                        if actual_ret_pct >= 0.4
                        else "BEARISH"
                        if actual_ret_pct <= -0.4
                        else "NEUTRAL"
                    )
                    # Directional sign accuracy
                    dir_correct = 1 if (pred_ret_pct >= 0) == (actual_ret_pct >= 0) else 0
                    abs_err = round(abs(pred_ret_pct - actual_ret_pct), 2)
                    signed_bias = round(actual_ret_pct - pred_ret_pct, 2)

                    conn.execute(
                        """
                        UPDATE predictions
                        SET status = 'EVALUATED',
                            actual_price = ?,
                            actual_return_pct = ?,
                            actual_direction = ?,
                            direction_correct = ?,
                            abs_error_pct = ?,
                            signed_bias_pct = ?,
                            evaluated_at = ?
                        WHERE id = ?
                        """,
                        (
                            round(matched, 2),
                            actual_ret_pct,
                            actual_dir,
                            dir_correct,
                            abs_err,
                            signed_bias,
                            now_iso,
                            row["id"],
                        ),
                    )
                    evaluated_count += 1
                conn.commit()

        return evaluated_count

    @staticmethod
    def get_calibration_profile(symbol: str) -> Dict[str, Any]:
        """
        Learn adaptive component weights (ML / External / Momentum) and damped systematic
        bias adjustments from past EVALUATED predictions. Uses symbol-specific evaluations
        when >= 3 exist, otherwise pools global evaluations across all tracked stocks.
        """
        PredictionTracker.init_db()
        sym = symbol.strip().upper()
        profile: Dict[str, Any] = {
            "isCalibrated": False,
            "scope": "Baseline Defaults (Observing)",
            "evaluatedCount": 0,
            "horizons": {},
        }

        with _DB_LOCK:
            with PredictionTracker._connect() as conn:
                sym_rows = conn.execute(
                    "SELECT * FROM predictions WHERE symbol = ? AND status = 'EVALUATED' ORDER BY id DESC LIMIT 100",
                    (sym,),
                ).fetchall()
                use_rows = sym_rows
                scope = f"{sym} Self-Learned"
                if len(sym_rows) < 3:
                    global_rows = conn.execute(
                        "SELECT * FROM predictions WHERE status = 'EVALUATED' ORDER BY id DESC LIMIT 200"
                    ).fetchall()
                    if len(global_rows) >= 3:
                        use_rows = global_rows
                        scope = "Global Portfolio Self-Learned"

        if len(use_rows) < 3:
            for h_key in ("1day", "1week", "1month"):
                profile["horizons"][h_key] = {
                    "weights": dict(DEFAULT_WEIGHTS),
                    "biasCorrectionPct": 0.0,
                }
            return profile

        profile["isCalibrated"] = True
        profile["scope"] = scope
        profile["evaluatedCount"] = len(use_rows)

        for h_key in ("1day", "1week", "1month"):
            h_rows = [r for r in use_rows if r["horizon"] == h_key]
            if len(h_rows) < 2:
                h_rows = use_rows

            # 1. Damped systematic bias correction (half-step damped by confidence)
            biases = [float(r["signed_bias_pct"]) for r in h_rows if r["signed_bias_pct"] is not None]
            avg_bias = (sum(biases) / len(biases)) if biases else 0.0
            damp = min(1.0, len(h_rows) / 10.0) * 0.4
            bias_corr = round(max(-2.5, min(2.5, avg_bias * damp)), 2)

            # 2. Evaluate directional hit rates per signal component
            scores = {"ml": 0.5, "external": 0.5, "stat": 0.5}
            for comp_key, col in [("ml", "ml_return_pct"), ("external", "external_shift_pct"), ("stat", "stat_return_pct")]:
                pairs = [
                    (float(r[col]), float(r["actual_return_pct"]))
                    for r in h_rows
                    if r[col] is not None and r["actual_return_pct"] is not None
                ]
                if len(pairs) >= 2:
                    acc = sum(1 for p, a in pairs if (p >= 0) == (a >= 0)) / len(pairs)
                    # Smooth against prior baseline (0.55)
                    scores[comp_key] = max(0.20, 0.5 * acc + 0.5 * 0.55)

            # Blend adaptive scores with baseline priors (0.60, 0.25, 0.15)
            raw_ml = DEFAULT_WEIGHTS["ml"] * (scores["ml"] / 0.55)
            raw_ext = DEFAULT_WEIGHTS["external"] * (scores["external"] / 0.55)
            raw_stat = DEFAULT_WEIGHTS["stat"] * (scores["stat"] / 0.55)
            total_w = raw_ml + raw_ext + raw_stat
            weights = {
                "ml": round(raw_ml / total_w, 3),
                "external": round(raw_ext / total_w, 3),
                "stat": round(1.0 - round(raw_ml / total_w, 3) - round(raw_ext / total_w, 3), 3),
            }

            profile["horizons"][h_key] = {
                "weights": weights,
                "biasCorrectionPct": bias_corr,
            }

        return profile

    @staticmethod
    def get_symbol_summary(symbol: str, limit: int = 18) -> Dict[str, Any]:
        """Return self-analysis metrics, active calibration state, and prediction history ledger."""
        PredictionTracker.init_db()
        sym = symbol.strip().upper()
        calibration = PredictionTracker.get_calibration_profile(sym)

        with _DB_LOCK:
            with PredictionTracker._connect() as conn:
                rows = conn.execute(
                    """
                    SELECT * FROM predictions
                    WHERE symbol = ?
                    ORDER BY prediction_date DESC, horizon_days ASC, id DESC
                    LIMIT ?
                    """,
                    (sym, limit),
                ).fetchall()

                all_eval = conn.execute(
                    "SELECT horizon, direction_correct, abs_error_pct FROM predictions WHERE symbol = ? AND status = 'EVALUATED'",
                    (sym,),
                ).fetchall()

                counts_row = conn.execute(
                    """
                    SELECT
                        COUNT(*) as total_cnt,
                        SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END) as pending_cnt,
                        SUM(CASE WHEN status = 'EVALUATED' THEN 1 ELSE 0 END) as eval_cnt
                    FROM predictions
                    WHERE symbol = ?
                    """,
                    (sym,),
                ).fetchone()

                global_eval = conn.execute(
                    "SELECT COUNT(*) as total_eval, AVG(direction_correct) as avg_acc, AVG(abs_error_pct) as avg_err FROM predictions WHERE status = 'EVALUATED'"
                ).fetchone()

        total_tracked = int(counts_row["total_cnt"] or 0)
        pending_count = int(counts_row["pending_cnt"] or 0)
        evaluated_count = int(counts_row["eval_cnt"] or 0)

        if evaluated_count > 0:
            sym_acc = round((sum(int(r["direction_correct"] or 0) for r in all_eval) / evaluated_count) * 100.0, 1)
            sym_mae = round(sum(float(r["abs_error_pct"] or 0.0) for r in all_eval) / evaluated_count, 2)
        else:
            sym_acc = None
            sym_mae = None

        records = []
        for r in rows:
            records.append({
                "id": r["id"],
                "symbol": r["symbol"],
                "predictionDate": r["prediction_date"],
                "horizon": r["horizon"],
                "horizonDays": r["horizon_days"],
                "targetEvalDate": r["target_eval_date"],
                "basePrice": r["base_price"],
                "predictedPrice": r["predicted_price"],
                "predictedReturnPct": r["predicted_return_pct"],
                "predictedDirection": r["predicted_direction"],
                "weightsUsed": r["weights_used"],
                "status": r["status"],
                "actualPrice": r["actual_price"],
                "actualReturnPct": r["actual_return_pct"],
                "actualDirection": r["actual_direction"],
                "directionCorrect": bool(r["direction_correct"]) if r["direction_correct"] is not None else None,
                "absErrorPct": r["abs_error_pct"],
                "signedBiasPct": r["signed_bias_pct"],
            })

        w_1w = calibration.get("horizons", {}).get("1week", {}).get("weights", DEFAULT_WEIGHTS)
        bias_1w = calibration.get("horizons", {}).get("1week", {}).get("biasCorrectionPct", 0.0)

        return {
            "symbol": sym,
            "totalTracked": total_tracked,
            "pendingCount": pending_count,
            "evaluatedCount": evaluated_count,
            "directionalAccuracyPct": sym_acc,
            "meanAbsoluteErrorPct": sym_mae,
            "globalEvaluatedCount": int(global_eval["total_eval"] or 0) if global_eval else 0,
            "globalAccuracyPct": round(float(global_eval["avg_acc"]) * 100.0, 1) if global_eval and global_eval["avg_acc"] is not None else None,
            "calibration": {
                "isCalibrated": calibration["isCalibrated"],
                "scope": calibration["scope"],
                "activeWeightsPct": {
                    "ml": round(w_1w["ml"] * 100, 1),
                    "external": round(w_1w["external"] * 100, 1),
                    "stat": round(w_1w["stat"] * 100, 1),
                },
                "biasCorrectionPct": bias_1w,
            },
            "records": records,
        }
