import { cn } from "@/lib/utils";
import { Loader2 } from "lucide-react";

interface Props {
  size?: "sm" | "md" | "lg";
  label?: string;
  className?: string;
}

export function Spinner({ size = "md", label, className }: Props) {
  const sizes = { sm: "h-4 w-4", md: "h-6 w-6", lg: "h-8 w-8" };
  return (
    <div className={cn("inline-flex items-center gap-2 text-zinc-500 dark:text-zinc-400", className)}>
      <Loader2 className={cn("animate-spin text-brand-500", sizes[size])} />
      {label && <span className="text-sm">{label}</span>}
    </div>
  );
}

export function FullPageSpinner({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3">
      <div className="relative h-12 w-12">
        <div className="absolute inset-0 rounded-full border-4 border-brand-100" />
        <div className="absolute inset-0 animate-spin rounded-full border-4 border-brand-500 border-t-transparent" />
      </div>
      <span className="text-sm text-zinc-500">{label}</span>
    </div>
  );
}
