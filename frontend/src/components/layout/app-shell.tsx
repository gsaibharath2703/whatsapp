"use client";

import Link from "next/link";
import { useRouter, usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { ChevronRight, LogOut, Menu, Sparkles, X } from "lucide-react";
import { api, clearTokens } from "@/lib/api";
import { cn } from "@/lib/utils";
import { FullPageSpinner } from "@/components/ui/spinner";

export type NavItem = { label: string; href: string; icon?: React.ReactNode; badge?: string };

type Me = {
  id: string;
  email: string;
  first_name: string | null;
  role_slug: string;
  vendor_id: string | null;
  vendor_name: string | null;
};

function initials(me: Me) {
  const name = (me.first_name || me.email || "").trim();
  if (!name) return "?";
  const parts = name.split(/[\s@.]+/).filter(Boolean);
  return parts
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");
}

export function AppShell({
  navItems,
  brand,
  children,
}: {
  navItems: NavItem[];
  brand: string;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const token = localStorage.getItem("access_token");
    if (!token) {
      router.replace("/login");
      return;
    }
    api
      .get<Me>("/api/v1/auth/me")
      .then(setMe)
      .catch(() => {
        clearTokens();
        router.replace("/login");
      })
      .finally(() => setLoading(false));
  }, [router]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  function logout() {
    api.post("/api/v1/auth/logout").catch(() => {});
    clearTokens();
    router.replace("/login");
  }

  if (loading || !me) {
    return (
      <div className="surface flex min-h-screen items-center justify-center">
        <FullPageSpinner label="Loading your workspace…" />
      </div>
    );
  }

  const navContent = (
    <>
      <Link
        href={navItems[0]?.href ?? "/"}
        className="group mb-6 flex items-center gap-2.5 px-2"
        onClick={() => setMobileOpen(false)}
      >
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-brand text-white shadow-soft transition-transform group-hover:scale-105">
          <span className="text-sm font-bold tracking-tight">{brand.slice(0, 1).toUpperCase()}</span>
        </div>
        <div className="leading-tight">
          <div className="text-sm font-bold tracking-tight text-zinc-900 dark:text-zinc-100">{brand}</div>
          <div className="text-[10px] uppercase tracking-wider text-zinc-400">WhatsApp Suite</div>
        </div>
      </Link>

      <nav className="flex-1 space-y-0.5">
        {navItems.map((it) => {
          const active =
            pathname === it.href ||
            (it.href !== "/admin" && it.href !== "/console" && pathname?.startsWith(it.href));
          return (
            <Link
              key={it.href}
              href={it.href}
              className={cn(
                "group/nav relative flex items-center justify-between rounded-xl px-3 py-2 text-sm font-medium transition-all duration-150 ease-spring",
                active
                  ? "bg-brand-50 text-brand-700 shadow-soft ring-1 ring-brand-100 dark:bg-brand-900/30 dark:text-brand-200 dark:ring-brand-800"
                  : "text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100",
              )}
            >
              <span className="flex items-center gap-2.5">
                <span
                  className={cn(
                    "inline-flex h-5 w-5 items-center justify-center transition-transform group-hover/nav:scale-110",
                    active ? "text-brand-600 dark:text-brand-300" : "text-zinc-500 dark:text-zinc-500",
                  )}
                >
                  {it.icon}
                </span>
                {it.label}
              </span>
              <span className="flex items-center gap-1">
                {it.badge && (
                  <span className="rounded-full bg-rose-500 px-1.5 text-[10px] font-bold leading-4 text-white">
                    {it.badge}
                  </span>
                )}
                <ChevronRight
                  className={cn(
                    "h-3.5 w-3.5 transition-all",
                    active
                      ? "translate-x-0 opacity-100 text-brand-500"
                      : "-translate-x-1 opacity-0 group-hover/nav:translate-x-0 group-hover/nav:opacity-100",
                  )}
                />
              </span>
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-zinc-200 pt-4 dark:border-zinc-800">
        <div className="mb-3 flex items-center gap-3 rounded-xl bg-zinc-50 p-3 dark:bg-zinc-800/50">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-accent text-xs font-bold text-white">
            {initials(me)}
          </div>
          <div className="min-w-0 leading-tight">
            <div className="truncate text-sm font-medium">{me.first_name || me.email.split("@")[0]}</div>
            <div className="truncate text-[10px] uppercase tracking-wider text-zinc-500">{me.role_slug}</div>
            {me.vendor_name && <div className="mt-0.5 truncate text-[10px] text-zinc-500">{me.vendor_name}</div>}
          </div>
        </div>
        <button
          onClick={logout}
          className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-zinc-600 transition hover:bg-rose-50 hover:text-rose-600 dark:text-zinc-300 dark:hover:bg-rose-950/40 dark:hover:text-rose-300"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </>
  );

  return (
    <div className="surface relative flex min-h-screen bg-gradient-mesh">
      <aside className="hidden w-64 shrink-0 border-r border-zinc-200 bg-white/70 p-4 backdrop-blur md:flex md:flex-col dark:border-zinc-800 dark:bg-zinc-900/70">
        {navContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 animate-fade-in bg-zinc-900/40 backdrop-blur-sm" onClick={() => setMobileOpen(false)} />
          <aside className="absolute left-0 top-0 flex h-full w-72 animate-slide-in-left flex-col border-r border-zinc-200 bg-white p-4 shadow-lift dark:border-zinc-800 dark:bg-zinc-900">
            <button
              onClick={() => setMobileOpen(false)}
              className="absolute right-3 top-3 rounded-lg p-1 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" />
            </button>
            {navContent}
          </aside>
        </div>
      )}

      <main className="flex flex-1 flex-col overflow-x-hidden">
        <header className="sticky top-0 z-30 glass flex items-center justify-between border-b border-zinc-200/70 px-4 py-3 md:hidden dark:border-zinc-800/70">
          <button
            onClick={() => setMobileOpen(true)}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-zinc-700 transition hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <div className="flex items-center gap-2 text-base font-bold">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-brand text-xs font-bold text-white">
              {brand.slice(0, 1).toUpperCase()}
            </div>
            {brand}
          </div>
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-accent text-xs font-bold text-white">
            {initials(me)}
          </div>
        </header>

        <div className="px-4 py-6 sm:px-6 lg:px-8 animate-fade-in-up">{children}</div>
      </main>
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
  eyebrow,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  eyebrow?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:mb-8 sm:flex-row sm:items-start sm:justify-between animate-fade-in-down">
      <div className="min-w-0">
        {eyebrow && (
          <div className="mb-1.5 text-xs font-semibold uppercase tracking-widest text-brand-600 dark:text-brand-400">
            {eyebrow}
          </div>
        )}
        <h1 className="text-2xl font-bold tracking-tight text-zinc-900 sm:text-3xl dark:text-zinc-100">
          {title}
        </h1>
        {description && (
          <p className="mt-1.5 max-w-2xl text-sm text-zinc-500 sm:text-[15px] dark:text-zinc-400">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function ComingSoon({ feature, phase }: { feature: string; phase: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-zinc-300 bg-white p-12 text-center shadow-soft dark:border-zinc-700 dark:bg-zinc-900 animate-fade-in-up">
      <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600 ring-1 ring-brand-100 dark:bg-brand-900/30 dark:text-brand-300 dark:ring-brand-800">
        <Sparkles className="h-7 w-7" />
      </div>
      <h3 className="text-lg font-semibold tracking-tight">{feature}</h3>
      <p className="mt-1.5 text-sm text-zinc-500 dark:text-zinc-400">
        Scheduled for <span className="font-medium text-zinc-700 dark:text-zinc-300">{phase}</span>. Inventory complete; implementation in progress.
      </p>
      <p className="mt-4 text-xs text-zinc-400">
        See <code className="rounded bg-zinc-100 px-1 py-0.5 text-[10px] dark:bg-zinc-800">docs/LINE_BY_LINE_PARITY_AUDIT.md</code>.
      </p>
    </div>
  );
}
