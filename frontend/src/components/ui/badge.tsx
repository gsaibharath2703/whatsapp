import * as React from "react";
import { cn } from "@/lib/utils";

type Tone = "neutral" | "brand" | "accent" | "success" | "warning" | "danger" | "info" | "muted";
type Size = "sm" | "md";

const TONES: Record<Tone, string> = {
  neutral:
    "bg-zinc-100 text-zinc-700 ring-1 ring-zinc-200 dark:bg-zinc-800 dark:text-zinc-300 dark:ring-zinc-700",
  brand:
    "bg-brand-50 text-brand-700 ring-1 ring-brand-200 dark:bg-brand-900/30 dark:text-brand-200 dark:ring-brand-800",
  accent:
    "bg-accent-50 text-accent-700 ring-1 ring-accent-200 dark:bg-accent-900/30 dark:text-accent-200 dark:ring-accent-800",
  success:
    "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-900/30 dark:text-emerald-200 dark:ring-emerald-800",
  warning:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-900/30 dark:text-amber-200 dark:ring-amber-800",
  danger:
    "bg-rose-50 text-rose-700 ring-1 ring-rose-200 dark:bg-rose-900/30 dark:text-rose-200 dark:ring-rose-800",
  info:
    "bg-sky-50 text-sky-700 ring-1 ring-sky-200 dark:bg-sky-900/30 dark:text-sky-200 dark:ring-sky-800",
  muted:
    "bg-zinc-50 text-zinc-500 ring-1 ring-zinc-200 dark:bg-zinc-900 dark:text-zinc-400 dark:ring-zinc-800",
};

const SIZES: Record<Size, string> = {
  sm: "px-2 py-0.5 text-[10px]",
  md: "px-2.5 py-1 text-xs",
};

interface Props extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: Tone;
  size?: Size;
  dot?: boolean;
  pulse?: boolean;
}

export function Badge({ tone = "neutral", size = "md", dot, pulse, className, children, ...props }: Props) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full font-medium tracking-wide",
        TONES[tone],
        SIZES[size],
        className,
      )}
      {...props}
    >
      {dot && (
        <span
          className={cn(
            "h-1.5 w-1.5 rounded-full",
            tone === "success" && "bg-emerald-500",
            tone === "warning" && "bg-amber-500",
            tone === "danger" && "bg-rose-500",
            tone === "info" && "bg-sky-500",
            tone === "brand" && "bg-brand-500",
            tone === "accent" && "bg-accent-500",
            (tone === "neutral" || tone === "muted") && "bg-zinc-500",
            pulse && "animate-pulse-soft",
          )}
        />
      )}
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status?: string | null }) {
  const s = (status || "").toUpperCase();
  if (s === "APPROVED") return <Badge tone="success" dot>APPROVED</Badge>;
  if (s === "PENDING") return <Badge tone="warning" dot pulse>PENDING</Badge>;
  if (s === "REJECTED") return <Badge tone="danger" dot>REJECTED</Badge>;
  if (s === "IN_APPEAL") return <Badge tone="info" dot>IN APPEAL</Badge>;
  if (s === "LOCAL") return <Badge tone="muted" dot>DRAFT</Badge>;
  return <Badge tone="neutral">{status || "—"}</Badge>;
}
