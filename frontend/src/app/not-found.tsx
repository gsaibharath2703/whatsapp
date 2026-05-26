import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="surface flex min-h-screen items-center justify-center px-6 py-12">
      <div className="max-w-md text-center">
        <div className="mb-6 text-6xl font-semibold text-brand-600">404</div>
        <h1 className="text-2xl font-semibold tracking-tight">Page not found</h1>
        <p className="mt-2 text-sm text-zinc-500">The page you&apos;re looking for has moved or was never created.</p>
        <Link href="/" className="mt-6 inline-block">
          <Button>Back to home</Button>
        </Link>
      </div>
    </main>
  );
}
