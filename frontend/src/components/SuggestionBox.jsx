import React, { useState } from 'react';
import {
  TrendingUp,
  TrendingDown,
  Minus,
  Briefcase,
  PlayCircle,
  DollarSign,
  Globe2,
  Newspaper,
  CheckCircle2,
  AlertTriangle,
  Info,
  ChevronDown,
  ChevronUp,
  Layers,
  Sparkles
} from 'lucide-react';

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

  const [expandedPillar, setExpandedPillar] = useState(null);

  const {
    direction,
    directionAction,
    directionColor,
    compositeScore,
    confidenceLabel,
    confidencePct,
    verdict,
    pillars = [],
    catalysts = [],
    warnings = [],
    orderBookValue,
    revenueGrowth,
    profitGrowth,
    operatingMargin,
    disclaimer
  } = suggestion;

  const directionConfig = {
    RAISE: {
      Icon: TrendingUp,
      title: 'RAISE EXPECTED',
      bgGradient: 'from-emerald-950/50 via-gray-900 to-gray-950',
      border: 'border-emerald-500/40',
      badge: 'bg-emerald-500 text-white shadow-emerald-500/20 shadow-lg',
      textColor: 'text-emerald-400',
      ring: 'ring-emerald-500/20',
      pillBg: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
    },
    FALL: {
      Icon: TrendingDown,
      title: 'FALL EXPECTED',
      bgGradient: 'from-rose-950/50 via-gray-900 to-gray-950',
      border: 'border-rose-500/40',
      badge: 'bg-rose-500 text-white shadow-rose-500/20 shadow-lg',
      textColor: 'text-rose-400',
      ring: 'ring-rose-500/20',
      pillBg: 'bg-rose-500/10 text-rose-400 border-rose-500/30'
    },
    CONSOLIDATE: {
      Icon: Minus,
      title: 'CONSOLIDATE / HOLD',
      bgGradient: 'from-amber-950/40 via-gray-900 to-gray-950',
      border: 'border-amber-500/40',
      badge: 'bg-amber-500 text-black shadow-amber-500/20 shadow-lg',
      textColor: 'text-amber-400',
      ring: 'ring-amber-500/20',
      pillBg: 'bg-amber-500/10 text-amber-400 border-amber-500/30'
    }
  };

  const cfg = directionConfig[directionAction] || directionConfig['CONSOLIDATE'];
  const { Icon } = cfg;

  const getPillarIcon = (name) => {
    if (name.includes('Committed')) return Briefcase;
    if (name.includes('Ongoing')) return PlayCircle;
    if (name.includes('Revenue')) return DollarSign;
    if (name.includes('News')) return Newspaper;
    return Globe2;
  };

  return (
    <div className={`bg-gradient-to-br ${cfg.bgGradient} border ${cfg.border} ring-1 ${cfg.ring} rounded-2xl p-6 mb-6 shadow-2xl transition-all duration-300`}>
      
      {/* ── Top Header Bar ── */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 pb-5 border-b border-gray-800">
        <div className="flex items-center gap-3.5">
          <div className={`w-12 h-12 rounded-xl flex items-center justify-center bg-gray-900/80 border ${cfg.border} shadow-inner`}>
            <Icon className={`w-6 h-6 ${cfg.textColor}`} />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs uppercase font-extrabold tracking-wider text-gray-400 flex items-center gap-1">
                <Sparkles className="w-3.5 h-3.5 text-blue-400" /> Fundamental & Global Macro Outlook
              </span>
              <span className={`px-2.5 py-0.5 rounded-full text-xs font-black tracking-wide ${cfg.badge}`}>
                {direction}
              </span>
            </div>
            <h2 className="text-lg font-black text-white mt-0.5 tracking-tight">
              AI Forecast: Stock Price is Projected to <span className={cfg.textColor}>{directionAction}</span>
            </h2>
          </div>
        </div>

        {/* Confidence Ring */}
        <ConfidenceRing pct={confidencePct} label={confidenceLabel} color={directionColor} />
      </div>

      {/* ── Key Executive Metrics Bar (Projects, Order Book, Rev, Margins) ── */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 my-5">
        <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-3">
          <div className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold flex items-center gap-1">
            <Briefcase className="w-3 h-3 text-blue-400" /> Committed Pipeline
          </div>
          <div className="text-sm font-bold text-white mt-1 truncate" title={orderBookValue}>
            {orderBookValue}
          </div>
          <div className="text-[10px] text-emerald-400 font-medium mt-0.5">Contracted Order Book</div>
        </div>

        <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-3">
          <div className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold flex items-center gap-1">
            <DollarSign className="w-3 h-3 text-emerald-400" /> Revenue Trajectory
          </div>
          <div className="text-sm font-bold text-white mt-1">
            {revenueGrowth}
          </div>
          <div className="text-[10px] text-gray-400 font-medium mt-0.5">Top-Line YoY Expansion</div>
        </div>

        <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-3">
          <div className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold flex items-center gap-1">
            <TrendingUp className="w-3 h-3 text-cyan-400" /> Profit Expansion
          </div>
          <div className="text-sm font-bold text-white mt-1">
            {profitGrowth}
          </div>
          <div className="text-[10px] text-emerald-400 font-medium mt-0.5">Net Profit Growth YoY</div>
        </div>

        <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-3">
          <div className="text-[10px] text-gray-400 uppercase tracking-wider font-semibold flex items-center gap-1">
            <Layers className="w-3 h-3 text-purple-400" /> Operating Margin
          </div>
          <div className="text-sm font-bold text-white mt-1">
            {operatingMargin}
          </div>
          <div className="text-[10px] text-gray-400 font-medium mt-0.5">Operating Efficiency</div>
        </div>
      </div>

      {/* ── Synthesis Verdict Banner ── */}
      <div className="bg-gray-900/60 border border-gray-800/80 rounded-xl p-4 mb-5">
        <div className="flex items-start gap-2.5">
          <div className={`mt-0.5 px-2 py-0.5 rounded text-[10px] font-bold uppercase shrink-0 ${cfg.pillBg}`}>
            Analysis Verdict
          </div>
          <p className="text-xs text-gray-200 leading-relaxed font-normal">
            {verdict}
          </p>
        </div>
      </div>

      {/* ── 5 Core Pillars Breakdown (Projects, Execution, Earnings, News, Global Macro) ── */}
      <div className="mb-5">
        <div className="flex items-center justify-between mb-3">
          <span className="text-xs uppercase font-extrabold tracking-wider text-gray-400 flex items-center gap-1.5">
            <Layers className="w-3.5 h-3.5 text-blue-400" /> 5 Analytical Pillars (Real Projects, Fundamentals & Global Impacts)
          </span>
          <span className="text-[10px] text-gray-500 font-mono">Excluded: 1W / 1M Price Projection Lines</span>
        </div>

        <div className="space-y-2.5">
          {pillars.map((p, idx) => {
            const PIcon = getPillarIcon(p.name);
            const isExpanded = expandedPillar === idx;
            const isBullish = p.signal === 'BULLISH';
            const isBearish = p.signal === 'BEARISH';

            return (
              <div
                key={p.name}
                className="bg-gray-900/60 border border-gray-800/80 hover:border-gray-700/80 rounded-xl transition-all overflow-hidden"
              >
                <div
                  onClick={() => setExpandedPillar(isExpanded ? null : idx)}
                  className="p-3.5 flex items-center justify-between cursor-pointer select-none"
                >
                  <div className="flex items-center gap-3">
                    <div className={`w-8 h-8 rounded-lg flex items-center justify-center ${
                      isBullish ? 'bg-emerald-500/10 text-emerald-400' :
                      isBearish ? 'bg-rose-500/10 text-rose-400' :
                      'bg-amber-500/10 text-amber-400'
                    }`}>
                      <PIcon className="w-4 h-4" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-white">{p.name}</span>
                        <span className="text-[10px] font-mono text-gray-500">({p.weight}% weight)</span>
                      </div>
                      <p className="text-[11px] text-gray-400 mt-0.5 line-clamp-1">{p.summary}</p>
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className={`text-[10px] font-extrabold px-2 py-0.5 rounded ${
                      isBullish ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/30' :
                      isBearish ? 'bg-rose-500/10 text-rose-400 border border-rose-500/30' :
                      'bg-amber-500/10 text-amber-400 border border-amber-500/30'
                    }`}>
                      {p.signal}
                    </span>
                    {isExpanded ? (
                      <ChevronUp className="w-4 h-4 text-gray-400" />
                    ) : (
                      <ChevronDown className="w-4 h-4 text-gray-400" />
                    )}
                  </div>
                </div>

                {/* Collapsible Details Drawer */}
                {isExpanded && p.items && p.items.length > 0 && (
                  <div className="px-4 pb-3.5 pt-1 border-t border-gray-800/60 bg-gray-950/40">
                    <div className="text-[10px] uppercase font-bold text-gray-500 mb-2">Verified Real-World Details:</div>
                    <ul className="space-y-1.5">
                      {p.items.map((item, i) => (
                        <li key={i} className="flex items-start gap-2 text-xs text-gray-300">
                          <span className="text-blue-400 mt-1 text-[10px]">▸</span>
                          <span>{item}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      {/* ── Bullish Catalysts vs Risk Warnings ── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 mb-4">
        <div className="bg-emerald-950/30 border border-emerald-900/40 rounded-xl p-3.5">
          <div className="flex items-center gap-1.5 mb-2.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
            <span className="text-xs font-bold text-emerald-400 uppercase tracking-wider">
              Primary Upside Drivers & Project Catalysts
            </span>
          </div>
          <ul className="space-y-2">
            {catalysts.map((cat, i) => (
              <li key={i} className="flex items-start gap-2 text-xs text-gray-300">
                <span className="text-emerald-500 font-bold shrink-0">✓</span>
                <span className="leading-snug">{cat}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="bg-rose-950/30 border border-rose-900/40 rounded-xl p-3.5">
          <div className="flex items-center gap-1.5 mb-2.5">
            <AlertTriangle className="w-4 h-4 text-rose-400" />
            <span className="text-xs font-bold text-rose-400 uppercase tracking-wider">
              Downside Risks & Global Sensitivities
            </span>
          </div>
          <ul className="space-y-2">
            {warnings.map((warn, i) => (
              <li key={i} className="flex items-start gap-2 text-xs text-gray-300">
                <span className="text-rose-500 font-bold shrink-0">!</span>
                <span className="leading-snug">{warn}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>

      {/* ── Composite Spectrum Meter ── */}
      <div className="bg-gray-900/70 border border-gray-800 rounded-xl p-3 mb-3.5">
        <div className="flex items-center justify-between text-xs mb-1.5">
          <span className="font-semibold text-gray-300">Composite Global & Business Score</span>
          <span className={`font-mono font-extrabold ${cfg.textColor}`}>
            {compositeScore > 0 ? '+' : ''}{compositeScore} / 100
          </span>
        </div>
        <div className="relative h-2.5 bg-gray-800 rounded-full overflow-hidden">
          <div className="absolute inset-y-0 left-1/2 w-0.5 bg-gray-500 z-10" />
          {compositeScore >= 0 ? (
            <div
              className="absolute top-0 h-full bg-emerald-500 rounded-r-full transition-all duration-700"
              style={{ left: '50%', width: `${Math.min(50, (compositeScore / 100) * 50)}%` }}
            />
          ) : (
            <div
              className="absolute top-0 h-full bg-rose-500 rounded-l-full transition-all duration-700"
              style={{ right: '50%', width: `${Math.min(50, (Math.abs(compositeScore) / 100) * 50)}%` }}
            />
          )}
        </div>
        <div className="flex justify-between text-[10px] font-mono text-gray-500 mt-1">
          <span>FALL RISK (-100)</span>
          <span>NEUTRAL (0)</span>
          <span>RAISE ADVANTAGE (+100)</span>
        </div>
      </div>

      {/* ── Compliance / Methodology Note ── */}
      <div className="flex items-start gap-1.5 pt-1 text-[10px] text-gray-500 leading-relaxed">
        <Info className="w-3.5 h-3.5 text-gray-600 shrink-0 mt-0.5" />
        <span>{disclaimer}</span>
      </div>

    </div>
  );
}
