"use client";

import { useEffect, useState } from "react";

interface ScoreRingProps {
  score: number;
  size?: number;
}

export function ScoreRing({ score, size = 104 }: ScoreRingProps) {
  const [visibleScore, setVisibleScore] = useState(0);
  const radius = 46;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (visibleScore / 100) * circumference;

  useEffect(() => {
    const timer = window.setTimeout(() => setVisibleScore(Math.max(0, Math.min(100, score))), 120);
    return () => window.clearTimeout(timer);
  }, [score]);

  return (
    <div
      className="relative shrink-0"
      style={{ width: size, height: size }}
      role="img"
      aria-label={`Match score ${score} out of 100`}
    >
      <svg viewBox="0 0 104 104" className="h-full w-full -rotate-90">
        <defs>
          <linearGradient id="score-gradient" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#f3c27b" />
            <stop offset="100%" stopColor="#d97706" />
          </linearGradient>
        </defs>
        <circle cx="52" cy="52" r={radius} fill="none" stroke="rgba(251,249,243,0.12)" strokeWidth="6" />
        <circle
          cx="52"
          cy="52"
          r={radius}
          fill="none"
          stroke="url(#score-gradient)"
          strokeWidth="6"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ transition: "stroke-dashoffset 1.1s cubic-bezier(0.22, 1, 0.36, 1)" }}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-serif text-[28px] leading-none text-cream">{score}</span>
        <span className="mt-1 text-[8.5px] uppercase tracking-[0.18em] text-cream/45">out of 100</span>
      </div>
    </div>
  );
}
