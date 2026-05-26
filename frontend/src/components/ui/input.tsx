import * as React from "react";
import { cn } from "@/lib/utils";

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  startIcon?: React.ReactNode;
  endIcon?: React.ReactNode;
  invalid?: boolean;
  hint?: string;
  error?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, startIcon, endIcon, invalid, hint, error, ...props }, ref) => {
    const showError = !!error;
    return (
      <div className="w-full">
        <div
          className={cn(
            "group relative flex h-10 w-full items-center rounded-lg border bg-white transition-all duration-150 ease-spring dark:bg-zinc-900",
            showError || invalid
              ? "border-rose-300 focus-within:border-rose-500 focus-within:shadow-glow-rose dark:border-rose-800"
              : "border-zinc-300 focus-within:border-brand-500 focus-within:shadow-glow dark:border-zinc-700",
          )}
        >
          {startIcon && (
            <span className="pl-3 text-zinc-400 transition-colors group-focus-within:text-brand-500">
              {startIcon}
            </span>
          )}
          <input
            ref={ref}
            className={cn(
              "h-full w-full rounded-lg bg-transparent px-3 text-sm placeholder:text-zinc-400 focus:outline-none disabled:cursor-not-allowed disabled:opacity-60",
              startIcon && "pl-2",
              endIcon && "pr-2",
              className,
            )}
            {...props}
          />
          {endIcon && <span className="pr-3 text-zinc-400">{endIcon}</span>}
        </div>
        {(hint || error) && (
          <p
            className={cn(
              "mt-1 text-xs",
              showError ? "text-rose-600 dark:text-rose-400" : "text-zinc-500 dark:text-zinc-400",
            )}
          >
            {error || hint}
          </p>
        )}
      </div>
    );
  },
);
Input.displayName = "Input";

export function Label({ children, className, ...props }: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return (
    <label
      className={cn("text-sm font-medium text-zinc-700 dark:text-zinc-300", className)}
      {...props}
    >
      {children}
    </label>
  );
}

export function Textarea({
  className,
  invalid,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement> & { invalid?: boolean }) {
  return (
    <textarea
      className={cn(
        "min-h-24 w-full rounded-lg border bg-white px-3 py-2 text-sm placeholder:text-zinc-400 transition-all duration-150 ease-spring focus:outline-none disabled:cursor-not-allowed disabled:opacity-60 dark:bg-zinc-900",
        invalid
          ? "border-rose-300 focus:border-rose-500 focus:shadow-glow-rose dark:border-rose-800"
          : "border-zinc-300 focus:border-brand-500 focus:shadow-glow dark:border-zinc-700",
        className,
      )}
      {...props}
    />
  );
}

export function Select({
  className,
  invalid,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement> & { invalid?: boolean }) {
  return (
    <select
      className={cn(
        "h-10 w-full rounded-lg border bg-white px-3 text-sm transition-all duration-150 ease-spring focus:outline-none disabled:cursor-not-allowed disabled:opacity-60 dark:bg-zinc-900",
        invalid
          ? "border-rose-300 focus:border-rose-500 focus:shadow-glow-rose dark:border-rose-800"
          : "border-zinc-300 focus:border-brand-500 focus:shadow-glow dark:border-zinc-700",
        className,
      )}
      {...props}
    />
  );
}
