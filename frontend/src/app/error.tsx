"use client";

import { useEffect } from "react";
import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    // eslint-disable-next-line no-console
    console.error("[app/error]", error);
  }, [error]);

  return (
    <main className="surface flex min-h-screen items-center justify-center px-6 py-12">
      <div className="max-w-md text-center">
        <div className="mb-6 text-6xl font-semibold text-rose-500">!</div>
        <h1 className="text-2xl font-semibold tracking-tight">Something went wrong</h1>
        <p className="mt-2 text-sm text-zinc-500">
          The application encountered an unexpected error. Try again, or contact support if it keeps happening.
        </p>
        {error.digest && <code className="mt-3 inline-block text-xs text-zinc-400">ref: {error.digest}</code>}
        <div className="mt-6 flex justify-center gap-2">
          <Button onClick={reset}>Try again</Button>
          <Link href="/"><Button variant="outline">Home</Button></Link>
        </div>
      </div>
    </main>
  );
}
