"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

interface TabItem<K extends string> {
  key: K;
  label: React.ReactNode;
  count?: number | null;
  icon?: React.ReactNode;
}

interface Props<K extends string> {
  items: ReadonlyArray<TabItem<K>>;
  value: K;
  onChange: (key: K) => void;
  variant?: "underline" | "pill" | "segment";
  className?: string;
}

export function Tabs<K extends string>({ items, value, onChange, variant = "underline", className }: Props<K>) {
  if (variant === "pill") {
    return (
      <div className={cn("inline-flex flex-wrap items-center gap-1", className)}>
        {items.map((it) => {
          const active = it.key === value;
          return (
            <button
              key={it.key}
              type="button"
              onClick={() => onChange(it.key)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-sm font-medium transition-all duration-150 ease-spring",
                active
                  ? "bg-brand-500 text-white shadow-soft"
                  : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800",
              )}
            >
              {it.icon}
              {it.label}
              {typeof it.count === "number" && (
                <span
                  className={cn(
                    "ml-0.5 rounded-full px-1.5 text-[10px] font-semibold",
                    active ? "bg-white/20 text-white" : "bg-zinc-200 text-zinc-600 dark:bg-zinc-700 dark:text-zinc-300",
                  )}
                >
                  {it.count}
                </span>
              )}
            </button>
          );
        })}
      </div>
    );
  }
  if (variant === "segment") {
    return (
      <div className={cn("inline-flex rounded-lg border border-zinc-200 bg-white p-1 dark:border-zinc-800 dark:bg-zinc-900", className)}>
        {items.map((it) => {
          const active = it.key === value;
          return (
            <button
              key={it.key}
              type="button"
              onClick={() => onChange(it.key)}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-all duration-150 ease-spring",
                active
                  ? "bg-zinc-900 text-white shadow-soft dark:bg-zinc-100 dark:text-zinc-900"
                  : "text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100",
              )}
            >
              {it.icon}
              {it.label}
            </button>
          );
        })}
      </div>
    );
  }
  // underline
  return (
    <div className={cn("flex gap-1 border-b border-zinc-200 dark:border-zinc-800", className)}>
      {items.map((it) => {
        const active = it.key === value;
        return (
          <button
            key={it.key}
            type="button"
            onClick={() => onChange(it.key)}
            className={cn(
              "group relative inline-flex items-center gap-1.5 px-3 py-2.5 text-sm font-medium transition-colors",
              active ? "text-brand-700 dark:text-brand-300" : "text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200",
            )}
          >
            {it.icon}
            {it.label}
            {typeof it.count === "number" && (
              <span
                className={cn(
                  "ml-0.5 rounded-full px-1.5 text-[10px] font-semibold",
                  active ? "bg-brand-100 text-brand-700 dark:bg-brand-900/50 dark:text-brand-200" : "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
                )}
              >
                {it.count}
              </span>
            )}
            <span
              className={cn(
                "pointer-events-none absolute inset-x-2 -bottom-px h-0.5 rounded-full transition-all duration-200 ease-spring",
                active ? "bg-brand-500 opacity-100" : "bg-transparent opacity-0 group-hover:bg-zinc-300/60 group-hover:opacity-100",
              )}
            />
          </button>
        );
      })}
    </div>
  );
}
