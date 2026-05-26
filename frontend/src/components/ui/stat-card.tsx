import * as React from "react";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "brand" | "accent" | "success" | "warning" | "danger" | "info";

interface Props {
  label: string;
  value: React.ReactNode;
  hint?: React.ReactNode;
  icon?: React.ReactNode;
  tone?: Tone;
  trend?: { direction: "up" | "down" | "flat"; label: string };
  className?: string;
}

const TONE_BG: Record<Tone, string> = {
  neutral: "from-zinc-50 to-white dark:from-zinc-900 dark:to-zinc-950",
  brand: "from-brand-50 to-white dark:from-brand-900/20 dark:to-zinc-950",
  accent: "from-accent-50 to-white dark:from-accent-900/20 dark:to-zinc-950",
  success: "from-emerald-50 to-white dark:from-emerald-900/20 dark:to-zinc-950",
  warning: "from-amber-50 to-white dark:from-amber-900/20 dark:to-zinc-950",
  danger: "from-rose-50 to-white dark:from-rose-900/20 dark:to-zinc-950",
  info: "from-sky-50 to-white dark:from-sky-900/20 dark:to-zinc-950",
};
const TONE_ICON: Record<Tone, string> = {
  neutral: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
  brand: "bg-brand-100 text-brand-700 dark:bg-brand-900/50 dark:text-brand-200",
  accent: "bg-accent-100 text-accent-700 dark:bg-accent-900/50 dark:text-accent-200",
  success: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/50 dark:text-emerald-200",
  warning: "bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-200",
  danger: "bg-rose-100 text-rose-700 dark:bg-rose-900/50 dark:text-rose-200",
  info: "bg-sky-100 text-sky-700 dark:bg-sky-900/50 dark:text-sky-200",
};

export function StatCard({ label, value, hint, icon, tone = "neutral", trend, className }: Props) {
  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-2xl border border-zinc-200 bg-gradient-to-br p-5 shadow-soft transition-all duration-200 ease-spring hover:-translate-y-0.5 hover:shadow-card dark:border-zinc-800 animate-fade-in-up",
        TONE_BG[tone],
        className,
      )}
    >
      <div className="flex items-start justify-between">
        <div>
          <div className="text-xs font-medium uppercase tracking-wider text-zinc-500 dark:text-zinc-400">{label}</div>
          <div className="mt-1.5 text-3xl font-bold tracking-tight text-zinc-900 dark:text-zinc-100">{value}</div>
          {hint && <div className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">{hint}</div>}
          {trend && (
            <div
              className={cn(
                "mt-2 inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold",
                trend.direction === "up" && "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300",
                trend.direction === "down" && "bg-rose-100 text-rose-700 dark:bg-rose-900/40 dark:text-rose-300",
                trend.direction === "flat" && "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
              )}
            >
              {trend.direction === "up" ? "↑" : trend.direction === "down" ? "↓" : "→"} {trend.label}
            </div>
          )}
        </div>
        {icon && (
          <div className={cn("inline-flex h-10 w-10 items-center justify-center rounded-xl", TONE_ICON[tone])}>
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}
