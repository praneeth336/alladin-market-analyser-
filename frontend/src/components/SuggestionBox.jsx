import React from 'react';
import {
  TrendingUp,
  TrendingDown,
  Minus,
  AlertTriangle,
  Zap,
  ShieldCheck,
  Target,
  Info,
  CheckCircle2,
  XCircle,
  BarChart3
} from 'lucide-react';

function ScoreBar({ score }) {
  // score: -100 to +100
  const pct = ((score + 100) / 200) * 100;
  const color =
    score >= 20 ? 'bg-emerald-500' :
    score <= -20 ? 'bg-rose-500' :
    'bg-amber-400';
  return (
    <div className="flex items-center gap-2">
      <div className="relative flex-1 h-1.5 bg-gray-800 rounded-full overflow-hidden">
        <div
          className={`absolute left-0 top-0 h-full rounded-full transition-all duration-700 ${color}`}
          style={{ width: `${Math.max(4, pct)}%` }}
        />
      </div>
      <span className={`text-[10px] font-mono font-semibold w-10 text-right ${score >= 20 ? 'text-emerald-400' : score <= -20 ? 'text-rose-400' : 'text-amber-400'}`}>
        {score > 0 ? '+' : ''}{score}
      </span>
    </div>
  );
}

function ConfidenceRing({ pct, label, color }) {
  const radius = 28;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (pct / 100) * circumference;
  const strokeColor =
    color === 'emerald' ? '#10b981' :
    color === 'rose' ? '#f43f5e' :
    '#f59e0b';

  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative w-16 h-16">
        <svg className="w-full h-full -rotate-90" viewBox="0 0 72 72">
          <circle cx="36" cy="36" r={radius} fill="none" stroke="#1f2937" strokeWidth="6" />
          <circle
            cx="36" cy="36" r={radius} fill="none"
            stroke={strokeColor} strokeWidth="6"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            style={{ transition: 'stroke-dashoffset 1s ease' }}
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className={`text-sm font-extrabold ${
            color === 'emerald' ? 'text-emerald-400' :
            color === 'rose' ? 'text-rose-400' : 'text-amber-400'
          }`}>{pct}%</span>
        </div>
      </div>
      <span className="text-[10px] text-gray-400 font-medium">{label} Confidence</span>
    </div>
  );
}

export default function SuggestionBox({ suggestion }) {
  if (!suggestion) return null;

  const {
    direction,
    strength,
    directionColor,
    compositeScore,
    confidenceLabel,
    confidencePct,
    verdict,
    targetPrice,
    potentialPct,
    currencySymbol,
    signalBreakdown = [],
    catalysts = [],
    warnings = [],
    disclaimer
  } = suggestion;

  const directionConfig = {
    BUY: {
      Icon: TrendingUp,
      bgGradient: 'from-emerald-900/40 to-emerald-950/60',
      border: 'border-emerald-500/40',
      badge: 'bg-emerald-500 text-white',
      ring: 'ring-emerald-500/20',
      textColor: 'text-emerald-400',
      glow: 'shadow-emerald-500/10'
    },
    SELL: {
      Icon: TrendingDown,
      bgGradient: 'from-rose-900/40 to-rose-950/60',
      border: 'border-rose-500/40',
      badge: 'bg-rose-500 text-white',
      ring: 'ring-rose-500/20',
      textColor: 'text-rose-400',
      glow: 'shadow-rose-500/10'
    },
    HOLD: {
      Icon: Minus,
      bgGradient: 'from-amber-900/30 to-amber-950/50',
      border: 'border-amber-500/40',
      badge: 'bg-amber-500 text-black',
      ring: 'ring-amber-500/20',
      textColor: 'text-amber-400',
      glow: 'shadow-amber-500/10'
    }
  };

  const cfg = directionConfig[direction] || directionConfig['HOLD'];
  const { Icon } = cfg;

  const signalDotColor = (sig) =>
    sig === 'BULLISH' ? 'bg-emerald-500' :
    sig === 'BEARISH' ? 'bg-rose-500' :
    'bg-amber-400';

  const signalTextColor = (sig) =>
    sig === 'BULLISH' ? 'text-emerald-400' :
    sig === 'BEARISH' ? 'text-rose-400' :
    'text-amber-400';

  return (
    <div className={`bg-gradient-to-br ${cfg.bgGradient} border ${cfg.border} ring-1 ${cfg.ring} rounded-xl p-5 mb-6 shadow-xl ${cfg.glow}`}>

      {/* ── Header ── */}
      <div className="flex items-start justify-between gap-4 mb-5">
        <div className="flex items-center gap-3">
          <div className={`flex items-center justify-center w-10 h-10 rounded-xl bg-gray-900/60 border ${cfg.border}`}>
            <Icon className={`w-5 h-5 ${cfg.textColor}`} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-base font-bold text-white">AI Suggestion</h2>
              <span className={`text-[10px] font-bold px-2 py-0.5 rounded ${cfg.badge}`}>
                {direction}
              </span>
              <span className="text-[10px] font-semibold text-gray-400 bg-gray-800 px-2 py-0.5 rounded">
                {strength} Signal
              </span>
            </div>
            <p className="text-xs text-gray-400 mt-0.5 flex items-center gap-1">
              <BarChart3 className="w-3 h-3" />
              Multi-factor composite analysis — technicals, fundamentals, risk & sentiment
            </p>
          </div>
        </div>

        {/* Confidence Ring */}
        <ConfidenceRing pct={confidencePct} label={confidenceLabel} color={directionColor} />
      </div>

      {/* ── Verdict + Target ── */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 mb-5">
        <div className="sm:col-span-2 bg-gray-900/50 rounded-lg p-3 border border-gray-800">
          <p className="text-xs text-gray-300 leading-relaxed">{verdict}</p>
        </div>
        <div className="bg-gray-900/50 rounded-lg p-3 border border-gray-800 flex flex-col justify-center items-center text-center">
          <div className="text-[10px] text-gray-400 uppercase tracking-wider mb-1 flex items-center gap-1">
            <Target className="w-3 h-3" /> 1-Month Target
          </div>
          <div className={`text-xl font-extrabold ${cfg.textColor}`}>
            {currencySymbol}{Number(targetPrice).toLocaleString()}
          </div>
          <div className={`text-xs font-semibold mt-0.5 ${potentialPct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
            {potentialPct >= 0 ? '▲' : '▼'} {potentialPct >= 0 ? '+' : ''}{potentialPct}% potential
          </div>
        </div>
      </div>

      {/* ── Signal Breakdown ── */}
      <div className="mb-5">
        <h3 className="text-[11px] font-semibold text-gray-400 uppercase tracking-wider mb-3 flex items-center gap-1.5">
          <Zap className="w-3 h-3 text-blue-400" /> Signal Breakdown
        </h3>
        <div className="space-y-2.5">
          {signalBreakdown.map((item) => (
            <div key={item.domain} className="bg-gray-900/40 rounded-lg px-3 py-2.5">
              <div className="flex items-center justify-between mb-1.5">
                <div className="flex items-center gap-2">
                  <span className={`w-1.5 h-1.5 rounded-full ${signalDotColor(item.signal)}`} />
                  <span className="text-[11px] font-semibold text-gray-200">{item.domain}</span>
                  <span className="text-[9px] text-gray-500">({item.weight}% weight)</span>
                </div>
                <span className={`text-[10px] font-bold ${signalTextColor(item.signal)}`}>
                  {item.signal}
                </span>
              </div>
              <ScoreBar score={item.score} />
              <p className="text-[10px] text-gray-500 mt-1 leading-relaxed">{item.detail}</p>
            </div>
          ))}
        </div>
      </div>

      {/* ── Catalysts & Warnings ── */}
      {(catalysts.length > 0 || warnings.length > 0) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-4">
          {catalysts.length > 0 && (
            <div className="bg-emerald-950/40 border border-emerald-800/30 rounded-lg p-3">
              <div className="flex items-center gap-1.5 mb-2">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                <span className="text-[11px] font-semibold text-emerald-400 uppercase tracking-wider">Bullish Catalysts</span>
              </div>
              <ul className="space-y-1.5">
                {catalysts.map((c, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-[11px] text-gray-300">
                    <span className="text-emerald-500 mt-0.5 shrink-0">•</span>
                    <span>{c}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {warnings.length > 0 && (
            <div className="bg-rose-950/40 border border-rose-800/30 rounded-lg p-3">
              <div className="flex items-center gap-1.5 mb-2">
                <AlertTriangle className="w-3.5 h-3.5 text-rose-400" />
                <span className="text-[11px] font-semibold text-rose-400 uppercase tracking-wider">Risk Warnings</span>
              </div>
              <ul className="space-y-1.5">
                {warnings.map((w, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-[11px] text-gray-300">
                    <span className="text-rose-500 mt-0.5 shrink-0">•</span>
                    <span>{w}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* ── Composite Score Bar ── */}
      <div className="bg-gray-900/50 rounded-lg px-3 py-2.5 mb-3 border border-gray-800">
        <div className="flex items-center justify-between mb-1.5">
          <span className="text-[11px] text-gray-400">Composite Score</span>
          <span className={`text-[11px] font-bold font-mono ${cfg.textColor}`}>
            {compositeScore > 0 ? '+' : ''}{compositeScore} / 100
          </span>
        </div>
        {/* Full spectrum bar: Bearish ←→ Bullish */}
        <div className="relative h-2 bg-gray-800 rounded-full overflow-hidden">
          <div className="absolute inset-y-0 left-1/2 w-px bg-gray-600 z-10" />
          {compositeScore >= 0 ? (
            <div
              className="absolute top-0 h-full bg-emerald-500 rounded-r-full"
              style={{ left: '50%', width: `${Math.min(50, (compositeScore / 100) * 50)}%` }}
            />
          ) : (
            <div
              className="absolute top-0 h-full bg-rose-500 rounded-l-full"
              style={{ right: '50%', width: `${Math.min(50, (Math.abs(compositeScore) / 100) * 50)}%` }}
            />
          )}
        </div>
        <div className="flex justify-between text-[9px] text-gray-600 mt-1">
          <span>BEARISH</span><span>NEUTRAL</span><span>BULLISH</span>
        </div>
      </div>

      {/* ── Disclaimer ── */}
      <div className="flex items-start gap-1.5">
        <Info className="w-3 h-3 text-gray-600 mt-0.5 shrink-0" />
        <p className="text-[10px] text-gray-600 leading-relaxed">{disclaimer}</p>
      </div>
    </div>
  );
}
