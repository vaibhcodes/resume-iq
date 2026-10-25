import React, { useEffect, useState } from 'react';
import {
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  Radar,
  ResponsiveContainer,
} from 'recharts';
import {
  AlertOctagon,
  AlertTriangle,
  Sparkles,
  Cpu,
  CheckCircle,
} from 'lucide-react';
import type { SubScoreItem, BulletCritique } from '../../types/audit';

interface ScoreBentoGridProps {
  overallScore: number;
  deterministicScore: number;
  llmRubricScore: number;
  subScores: SubScoreItem[];
  bulletCritiques: BulletCritique[];
  onJumpToBullets?: (severity?: string) => void;
}

export const ScoreBentoGrid: React.FC<ScoreBentoGridProps> = ({
  overallScore,
  deterministicScore,
  llmRubricScore,
  subScores,
  bulletCritiques,
  onJumpToBullets,
}) => {
  // Animated circular SVG progress state
  const [animatedScore, setAnimatedScore] = useState(0);

  useEffect(() => {
    const timer = setTimeout(() => {
      setAnimatedScore(overallScore);
    }, 150);
    return () => clearTimeout(timer);
  }, [overallScore]);

  // SVG Gauge calculations
  const radius = 62;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (Math.min(100, Math.max(0, animatedScore)) / 100) * circumference;

  const getScoreTheme = (score: number) => {
    if (score >= 80) {
      return {
        text: 'text-emerald-400',
        stroke: '#10b981',
        bgGlow: 'shadow-emerald-500/20',
        label: 'ATS Optimized',
        gradient: 'from-emerald-500 to-teal-400',
      };
    }
    if (score >= 60) {
      return {
        text: 'text-amber-400',
        stroke: '#f59e0b',
        bgGlow: 'shadow-amber-500/20',
        label: 'Needs Metric Polish',
        gradient: 'from-amber-500 to-yellow-400',
      };
    }
    return {
      text: 'text-rose-400',
      stroke: '#f43f5e',
      bgGlow: 'shadow-rose-500/20',
      label: 'Critical Gaps Detected',
      gradient: 'from-rose-500 to-pink-500',
    };
  };

  const theme = getScoreTheme(overallScore);

  // Critique counts
  const criticalCount = bulletCritiques.filter(
    (c) => c.severity === 'CRITICAL' || c.severity === 'HIGH'
  ).length;
  const highImpactCount = bulletCritiques.filter(
    (c) => c.severity === 'HIGH_IMPACT' || c.severity === 'MEDIUM'
  ).length;
  const polishCount = bulletCritiques.filter(
    (c) => c.severity === 'OPTIONAL_POLISH' || c.severity === 'LOW'
  ).length;

  // Radar Data formatted
  const radarData = subScores.map((p) => {
    const shortName = p.category_name.replace(/Pillar \d+:\s*/, '').slice(0, 16);
    const pct = Math.round((p.earned_points / p.max_points) * 100);
    return {
      pillar: shortName,
      fullName: p.category_name,
      score: pct,
    };
  });

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      {/* Left Card: Animated SVG Circular Gauge & Issue Counts */}
      <div className="lg:col-span-5 audit-card p-6 flex flex-col justify-between shadow-xl">
        <div>
          <div className="flex items-center justify-between pb-3 border-b border-surface-800">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Overall Resume IQ
            </span>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-surface-950 text-slate-400 border border-surface-800">
              Deterministic Hybrid
            </span>
          </div>

          {/* Animated Circular Gauge */}
          <div className="flex flex-col items-center justify-center my-4">
            <div className="relative w-44 h-44 flex items-center justify-center">
              <svg className="w-full h-full transform -rotate-90" viewBox="0 0 150 150">
                {/* Background Track */}
                <circle
                  cx="75"
                  cy="75"
                  r={radius}
                  stroke="#1e293b"
                  strokeWidth="11"
                  fill="transparent"
                />
                {/* Dynamic Animated Progress Track */}
                <circle
                  cx="75"
                  cy="75"
                  r={radius}
                  stroke={theme.stroke}
                  strokeWidth="11"
                  fill="transparent"
                  strokeDasharray={circumference}
                  strokeDashoffset={strokeDashoffset}
                  strokeLinecap="round"
                  className="transition-all duration-1000 ease-out"
                />
              </svg>

              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className={`text-4xl font-black font-mono tracking-tight ${theme.text}`}>
                  {overallScore.toFixed(1)}
                </span>
                <span className="text-[11px] font-medium text-slate-500 uppercase tracking-widest mt-0.5">
                  out of 100
                </span>
                <span className="text-[10px] font-semibold text-slate-300 mt-1 px-2 py-0.5 rounded bg-surface-950/80 border border-surface-800">
                  {theme.label}
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Blocker Summary Count Row */}
        <div className="pt-3 border-t border-surface-800/80 space-y-2">
          <span className="text-[11px] font-semibold text-slate-400 block">
            Deduction & Rewrite Action Items
          </span>
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => onJumpToBullets && onJumpToBullets('CRITICAL')}
              className="p-2 rounded-xl bg-rose-500/10 border border-rose-500/25 hover:border-rose-500/50 hover:bg-rose-500/15 transition-all text-center group cursor-pointer"
            >
              <div className="flex items-center justify-center space-x-1 text-rose-400">
                <AlertOctagon className="w-3.5 h-3.5" />
                <span className="text-sm font-bold font-mono">{criticalCount}</span>
              </div>
              <span className="text-[10px] text-rose-300 block mt-0.5 font-medium group-hover:underline">
                Critical
              </span>
            </button>

            <button
              type="button"
              onClick={() => onJumpToBullets && onJumpToBullets('HIGH_IMPACT')}
              className="p-2 rounded-xl bg-amber-500/10 border border-amber-500/25 hover:border-amber-500/50 hover:bg-amber-500/15 transition-all text-center group cursor-pointer"
            >
              <div className="flex items-center justify-center space-x-1 text-amber-400">
                <AlertTriangle className="w-3.5 h-3.5" />
                <span className="text-sm font-bold font-mono">{highImpactCount}</span>
              </div>
              <span className="text-[10px] text-amber-300 block mt-0.5 font-medium group-hover:underline">
                High Impact
              </span>
            </button>

            <button
              type="button"
              onClick={() => onJumpToBullets && onJumpToBullets('OPTIONAL_POLISH')}
              className="p-2 rounded-xl bg-purple-500/10 border border-purple-500/25 hover:border-purple-500/50 hover:bg-purple-500/15 transition-all text-center group cursor-pointer"
            >
              <div className="flex items-center justify-center space-x-1 text-purple-400">
                <Sparkles className="w-3.5 h-3.5" />
                <span className="text-sm font-bold font-mono">{polishCount}</span>
              </div>
              <span className="text-[10px] text-purple-300 block mt-0.5 font-medium group-hover:underline">
                Polish
              </span>
            </button>
          </div>
        </div>
      </div>

      {/* Center & Right Cards: 6-Pillar Radar and Engine Split */}
      <div className="lg:col-span-7 space-y-5 flex flex-col justify-between">
        {/* Radar Chart Card */}
        <div className="audit-card p-6 shadow-xl flex-1 flex flex-col justify-between">
          <div className="flex items-center justify-between pb-2 border-b border-surface-800">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              6-Pillar Strength Radar
            </h4>
            <span className="text-[11px] text-slate-500">
              Parseability • Depth • Impact • Skill • Grammar • Style
            </span>
          </div>

          <div className="w-full h-64 flex items-center justify-center py-2">
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart cx="50%" cy="50%" outerRadius="70%" data={radarData}>
                <PolarGrid stroke="#334155" />
                <PolarAngleAxis
                  dataKey="pillar"
                  stroke="#94a3b8"
                  tick={{ fill: '#94a3b8', fontSize: 11, fontWeight: 500 }}
                />
                <PolarRadiusAxis
                  angle={30}
                  domain={[0, 100]}
                  stroke="#475569"
                  tick={{ fill: '#64748b', fontSize: 9 }}
                />
                <Radar
                  name="Score %"
                  dataKey="score"
                  stroke="#6366f1"
                  fill="#4f46e5"
                  fillOpacity={0.45}
                />
              </RadarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Engine Split Bento Bar */}
        <div className="grid grid-cols-2 gap-4">
          <div className="audit-card p-4">
            <div className="flex items-center space-x-2 text-xs font-semibold text-sky-400">
              <Cpu className="w-4 h-4" />
              <span>Deterministic NLP (70%)</span>
            </div>
            <div className="flex items-baseline space-x-1.5 mt-2">
              <span className="text-2xl font-bold font-mono text-white">
                {deterministicScore.toFixed(1)}
              </span>
              <span className="text-xs text-slate-500">/ 70 pts</span>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Math regex, POS verb potency & exact skill proof
            </p>
          </div>

          <div className="audit-card p-4">
            <div className="flex items-center space-x-2 text-xs font-semibold text-purple-400">
              <CheckCircle className="w-4 h-4" />
              <span>XYZ Accomplishment (30%)</span>
            </div>
            <div className="flex items-baseline space-x-1.5 mt-2">
              <span className="text-2xl font-bold font-mono text-white">
                {llmRubricScore.toFixed(1)}
              </span>
              <span className="text-xs text-slate-500">/ 30 pts</span>
            </div>
            <p className="text-[10px] text-slate-500 mt-1">
              Structured boolean rubric checklist [X, Y, Z]
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
