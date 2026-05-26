import * as React from "react";
import { cn } from "@/lib/utils";

type Variant = "default" | "elevated" | "gradient" | "glass" | "outline";

interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: Variant;
  interactive?: boolean;
  padding?: "sm" | "md" | "lg" | "none";
}

const VARIANTS: Record<Variant, string> = {
  default:
    "surface-card border shadow-soft",
  elevated:
    "surface-card border shadow-card",
  gradient:
    "bg-gradient-brand text-white shadow-card border border-brand-400/20",
  glass: "glass border border-white/30 dark:border-white/10",
  outline: "border border-zinc-200 dark:border-zinc-800",
};

const PADDING = {
  none: "p-0",
  sm: "p-4",
  md: "p-6",
  lg: "p-8",
} as const;

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ className, variant = "default", padding = "md", interactive = false, ...props }, ref) => (
    <div
      ref={ref}
      className={cn(
        "rounded-2xl transition-all duration-200 ease-spring animate-fade-in-up",
        VARIANTS[variant],
        PADDING[padding],
        interactive && "cursor-pointer hover:-translate-y-0.5 hover:shadow-lift",
        className,
      )}
      {...props}
    />
  ),
);
Card.displayName = "Card";

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("mb-4 flex items-start justify-between gap-3", className)} {...props} />;
}
export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return (
    <h3
      className={cn("text-base font-semibold tracking-tight text-zinc-900 dark:text-zinc-100", className)}
      {...props}
    />
  );
}
export function CardDescription({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn("text-sm text-zinc-500 dark:text-zinc-400", className)} {...props} />;
}
export function CardFooter({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn("mt-4 flex items-center justify-end gap-2 border-t border-zinc-200 pt-4 dark:border-zinc-800", className)}
      {...props}
    />
  );
}
