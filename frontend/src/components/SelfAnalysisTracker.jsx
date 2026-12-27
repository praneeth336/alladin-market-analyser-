import React, { useState, useEffect } from 'react';
import {
  History,
  CheckCircle2,
  XCircle,
  Clock,
  RefreshCw,
  SlidersHorizontal,
  Sparkles,
  Target
} from 'lucide-react';
import axios from 'axios';

export default function SelfAnalysisTracker({ selfAnalysis, symbol, currency = 'INR' }) {
  const [data, setData] = useState(selfAnalysis);
  const [evaluating, setEvaluating] = useState(false);
  const [evalMessage, setEvalMessage] = useState(null);

  useEffect(() => {
    setData(selfAnalysis);
    setEvalMessage(null);
  }, [selfAnalysis, symbol]);

  if (!data) return null;

  const currencySymbol = currency === 'INR' ? '₹' : '$';
  const calibration = data.calibration || {};
  const weights = calibration.activeWeightsPct || { ml: 60, external: 25, stat: 15 };
  const records = data.records || [];

  const handleEvaluateNow = () => {
    setEvaluating(true);
    setEvalMessage(null);
    axios.post(`/api/predictions/evaluate?symbol=${encodeURIComponent(symbol)}`)
      .then((res) => {
        setData(res.data);
        const count = res.data?.newlyEvaluated || 0;
        setEvalMessage(
          count > 0
            ? `Evaluated ${count} overdue prediction(s) & updated calibration.`
            : 'All recorded predictions are checked. Waiting for future eval dates.'
        );
      })
      .catch(() => {
        setEvalMessage('Unable to evaluate predictions right now.');
      })
      .finally(() => setEvaluating(false));
  };

  const horizonLabel = (h) => {
    if (h === '1day') return '1-Day';
    if (h === '1week') return '1-Week';
    if (h === '1month') return '1-Month';
    return h;
  };

  return (
    <div className="bg-[#111827] border border-gray-800 rounded-xl p-6 mb-6 shadow-sm">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 pb-4 mb-5 border-b border-gray-800">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-gradient-to-tr from-indigo-600 to-purple-600 flex items-center justify-center text-white shadow-md shadow-indigo-500/20">
            <History className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base sm:text-lg font-bold text-white flex flex-wrap items-center gap-2">
              Self-Analysis &amp; Prediction Accuracy Ledger
              <span className={`text-[10px] font-bold px-2 py-0.5 rounded border ${
                calibration.isCalibrated
                  ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                  : 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30'
              }`}>
                {calibration.isCalibrated ? 'AUTO-CALIBRATED' : 'RECORDING BASELINE'}
              </span>
            </h2>
            <p className="text-xs text-gray-400">
              Automatically logs daily predictions for {data.symbol}, compares against actual future closes, and recalibrates blend weights
            </p>
          </div>
        </div>

        <button
          onClick={handleEvaluateNow}
          disabled={evaluating}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-gray-900 hover:bg-gray-800 text-indigo-400 border border-gray-700 transition-colors shrink-0"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${evaluating ? 'animate-spin' : ''}`} />
          {evaluating ? 'Checking...' : 'Check Due Evaluations'}
        </button>
      </div>

      {evalMessage && (
        <div className="mb-4 px-3.5 py-2 rounded-lg bg-indigo-500/10 border border-indigo-500/30 text-xs text-indigo-300 flex items-center gap-2">
          <Sparkles className="w-3.5 h-3.5 shrink-0" />
          <span>{evalMessage}</span>
        </div>
      )}

      {/* KPI Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5 mb-5">
        <div className="bg-gray-900/80 border border-gray-800 rounded-xl p-3.5">
          <div className="text-[10px] text-gray-400 uppercase font-semibold tracking-wider">Predictions Recorded</div>
          <div className="text-xl font-extrabold text-white mt-1">{data.totalTracked || 0}</div>
          <div className="text-[11px] text-amber-400 mt-0.5 flex items-center gap-1">
            <Clock className="w-3 h-3" /> {data.pendingCount || 0} awaiting target date
          </div>
        </div>

        <div className="bg-gray-900/80 border border-gray-800 rounded-xl p-3.5">
          <div className="text-[10px] text-gray-400 uppercase font-semibold tracking-wider">Live Hit Accuracy</div>
          <div className="text-xl font-extrabold text-emerald-400 mt-1">
            {data.directionalAccuracyPct != null ? `${data.directionalAccuracyPct}%` : 'Awaiting'}
          </div>
          <div className="text-[11px] text-gray-400 mt-0.5">
            {data.evaluatedCount || 0} evaluated ({data.globalEvaluatedCount || 0} portfolio total)
          </div>
        </div>

        <div className="bg-gray-900/80 border border-gray-800 rounded-xl p-3.5">
          <div className="text-[10px] text-gray-400 uppercase font-semibold tracking-wider">Mean Abs. Error (MAE)</div>
          <div className="text-xl font-extrabold text-white mt-1">
            {data.meanAbsoluteErrorPct != null ? `±${data.meanAbsoluteErrorPct}%` : '—'}
          </div>
          <div className="text-[11px] text-gray-400 mt-0.5">
            Bias drift adj: <span className="text-cyan-400 font-semibold">{calibration.biasCorrectionPct > 0 ? '+' : ''}{calibration.biasCorrectionPct || 0}%</span>
          </div>
        </div>

        <div className="bg-gray-900/80 border border-gray-800 rounded-xl p-3.5">
          <div className="text-[10px] text-gray-400 uppercase font-semibold tracking-wider flex items-center gap-1">
            <SlidersHorizontal className="w-3 h-3 text-indigo-400" /> Active Blend Weights
          </div>
          <div className="text-sm font-bold text-white mt-1.5 font-mono">
            {weights.ml}% ML / {weights.external}% Ext / {weights.stat}% Mom
          </div>
          <div className="text-[11px] text-indigo-300 mt-1 truncate" title={calibration.scope}>
            {calibration.scope || 'Baseline Defaults'}
          </div>
        </div>
      </div>

      {/* Recorded Ledger Table */}
      {records.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-gray-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-gray-900/90 text-gray-400 uppercase text-[10px] tracking-wider border-b border-gray-800">
              <tr>
                <th className="py-2.5 px-3">Recorded</th>
                <th className="py-2.5 px-3">Horizon</th>
                <th className="py-2.5 px-3">Base Price</th>
                <th className="py-2.5 px-3">Predicted Target</th>
                <th className="py-2.5 px-3">Eval Due Date</th>
                <th className="py-2.5 px-3">Actual Close</th>
                <th className="py-2.5 px-3">Error</th>
                <th className="py-2.5 px-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-800/70 bg-gray-950/30">
              {records.map((rec) => {
                const isUp = rec.predictedReturnPct >= 0;
                return (
                  <tr key={rec.id} className="hover:bg-gray-900/40 transition-colors">
                    <td className="py-2.5 px-3 font-mono text-gray-300">{rec.predictionDate}</td>
                    <td className="py-2.5 px-3 font-semibold text-white">{horizonLabel(rec.horizon)}</td>
                    <td className="py-2.5 px-3 font-mono text-gray-300">{currencySymbol}{rec.basePrice?.toLocaleString()}</td>
                    <td className="py-2.5 px-3 font-mono">
                      <span className="text-white font-semibold">{currencySymbol}{rec.predictedPrice?.toLocaleString()}</span>
                      <span className={`ml-1.5 text-[11px] font-bold ${isUp ? 'text-emerald-400' : 'text-rose-400'}`}>
                        ({isUp ? '+' : ''}{rec.predictedReturnPct}%)
                      </span>
                    </td>
                    <td className="py-2.5 px-3 font-mono text-gray-400">{rec.targetEvalDate}</td>
                    <td className="py-2.5 px-3 font-mono">
                      {rec.actualPrice != null ? (
                        <>
                          <span className="text-white">{currencySymbol}{rec.actualPrice.toLocaleString()}</span>
                          <span className={`ml-1 text-[11px] ${rec.actualReturnPct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                            ({rec.actualReturnPct >= 0 ? '+' : ''}{rec.actualReturnPct}%)
                          </span>
                        </>
                      ) : (
                        <span className="text-gray-500">Pending</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-gray-300">
                      {rec.absErrorPct != null ? `±${rec.absErrorPct}%` : '—'}
                    </td>
                    <td className="py-2.5 px-3">
                      {rec.status === 'PENDING' ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-amber-500/10 text-amber-400 border border-amber-500/30 text-[10px] font-semibold">
                          <Clock className="w-3 h-3" /> PENDING
                        </span>
                      ) : rec.directionCorrect ? (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 text-[10px] font-semibold">
                          <CheckCircle2 className="w-3 h-3" /> HIT
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-rose-500/10 text-rose-400 border border-rose-500/30 text-[10px] font-semibold">
                          <XCircle className="w-3 h-3" /> MISS
                        </span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
