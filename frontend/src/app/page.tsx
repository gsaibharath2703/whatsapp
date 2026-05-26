import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function LandingPage() {
  return (
    <main className="surface min-h-screen">
      <header className="container mx-auto flex items-center justify-between px-6 py-6">
        <div className="text-xl font-semibold tracking-tight text-brand-600">IonoraConnect</div>
        <nav className="flex items-center gap-2">
          <Link href="/contact"><Button variant="ghost" size="sm">Contact</Button></Link>
          <Link href="/login"><Button variant="ghost" size="sm">Login</Button></Link>
          <Link href="/register"><Button size="sm">Get Started</Button></Link>
        </nav>
      </header>

      <section className="container mx-auto grid gap-8 px-6 py-20 md:grid-cols-2 md:items-center">
        <div>
          <h1 className="text-4xl font-bold leading-tight tracking-tight md:text-5xl">
            WhatsApp marketing &amp; chat,<br />built for growing teams.
          </h1>
          <p className="mt-4 text-lg text-zinc-600 dark:text-zinc-400">
            Campaigns, templates, a shared inbox, bot flows, and the Meta Cloud API — all in one console.
          </p>
          <div className="mt-8 flex gap-3">
            <Link href="/register"><Button size="lg">Create account</Button></Link>
            <Link href="/login"><Button variant="outline" size="lg">Sign in</Button></Link>
          </div>
        </div>
        <div className="rounded-2xl border border-zinc-200 bg-white p-8 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
          <ul className="space-y-3 text-sm">
            <li>✓ Multi-vendor SaaS with isolation</li>
            <li>✓ Bulk WhatsApp campaigns + templates</li>
            <li>✓ Real-time team inbox with assignment</li>
            <li>✓ Visual bot-flow builder</li>
            <li>✓ Open API for third-party integrations</li>
            <li>✓ Stripe / Razorpay / Paystack / PayPal / UPI</li>
          </ul>
        </div>
      </section>

      <footer className="container mx-auto border-t border-zinc-200 px-6 py-6 text-sm text-zinc-500 dark:border-zinc-800 dark:text-zinc-400">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span>© {new Date().getFullYear()} IONORA INTERNATIONAL PRIVATE LIMITED</span>
          <span className="flex gap-3">
            <Link href="/terms/terms-and-conditions" className="hover:underline">Terms</Link>
            <Link href="/terms/privacy-policy" className="hover:underline">Privacy</Link>
            <Link href="/terms/refund-policy" className="hover:underline">Refund</Link>
            <Link href="/contact" className="hover:underline">Contact</Link>
          </span>
        </div>
      </footer>
    </main>
  );
}
