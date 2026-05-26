"use client";

import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

type Plan = {
  id: string;
  slug: string;
  name: string;
  is_free: boolean;
  is_popular: boolean;
  monthly_price: string | null;
  yearly_price: string | null;
  currency: string;
  features: Record<string, number | string | boolean>;
};

type MySub = {
  vendor_id: string;
  stripe_subscription: { id: string | null; status: string | null; price: string | null; ends_at: string | null } | null;
  manual_subscription: { id: string; plan_id: string; status: string; amount: string | null; currency: string | null; txn_reference: string | null } | null;
};

export default function SubscriptionPage() {
  const [cycle, setCycle] = useState<"monthly" | "yearly">("monthly");
  const plans = useQuery({ queryKey: ["plans"], queryFn: () => api.get<Plan[]>("/api/v1/subscriptions/plans") });
  const mine = useQuery({ queryKey: ["my-sub"], queryFn: () => api.get<MySub>("/api/v1/subscriptions") });

  const subscribe = useMutation({
    mutationFn: (plan_slug: string) => api.post<{ configured: boolean; response?: { url?: string }; message?: string }>("/api/v1/subscriptions/create", { plan_slug, cycle }),
    onSuccess: (data) => {
      if (!data.configured) {
        toast.error(data.message ?? "Stripe is not configured.");
        return;
      }
      const url = data.response?.url;
      if (url) window.location.href = url;
    },
    onError: (e: any) => toast.error(e?.detail ?? "Could not create subscription"),
  });

  const manualProceed = useMutation({
    mutationFn: (plan_slug: string) => api.post("/api/v1/subscriptions/manual/proceed", { plan_slug, payment_method: "manual_bank" }),
    onSuccess: () => toast.success("Manual subscription request created — admin will review."),
  });

  return (
    <>
      <PageHeader title="Subscription" description="Choose a plan, request manual approval, or manage Stripe billing." />

      <Card className="mb-4">
        <CardTitle>Current subscription</CardTitle>
        {!mine.data && <CardDescription>Loading…</CardDescription>}
        {mine.data && !mine.data.stripe_subscription && !mine.data.manual_subscription && <CardDescription>No active subscription — pick a plan below.</CardDescription>}
        {mine.data?.stripe_subscription && (
          <CardDescription>
            Stripe subscription <code className="text-xs">{mine.data.stripe_subscription.id}</code> · status <b>{mine.data.stripe_subscription.status}</b>
          </CardDescription>
        )}
        {mine.data?.manual_subscription && (
          <CardDescription>
            Manual subscription · plan <code>{mine.data.manual_subscription.plan_id}</code> · status <b>{mine.data.manual_subscription.status}</b>
          </CardDescription>
        )}
      </Card>

      <div className="mb-4 flex items-center gap-2">
        <Button size="sm" variant={cycle === "monthly" ? "primary" : "outline"} onClick={() => setCycle("monthly")}>Monthly</Button>
        <Button size="sm" variant={cycle === "yearly" ? "primary" : "outline"} onClick={() => setCycle("yearly")}>Yearly</Button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {plans.data?.map((plan) => (
          <Card key={plan.id} className={plan.is_popular ? "border-brand-400" : undefined}>
            <CardTitle>{plan.name}{plan.is_popular ? " ★" : ""}</CardTitle>
            <div className="mt-2 text-3xl font-semibold">
              {plan.currency} {cycle === "monthly" ? plan.monthly_price ?? "0" : plan.yearly_price ?? "0"}
              <span className="text-sm font-normal text-zinc-500"> / {cycle === "monthly" ? "mo" : "yr"}</span>
            </div>
            <ul className="mt-4 space-y-1 text-sm text-zinc-600 dark:text-zinc-300">
              {Object.entries(plan.features ?? {}).map(([key, value]) => (
                <li key={key}>• {key.replaceAll("_", " ")}: {value === -1 ? "unlimited" : String(value)}</li>
              ))}
            </ul>
            <div className="mt-5 flex flex-col gap-2">
              <Button onClick={() => subscribe.mutate(plan.slug)} disabled={subscribe.isPending}>Subscribe</Button>
              {!plan.is_free && (
                <Button variant="outline" size="sm" onClick={() => manualProceed.mutate(plan.slug)} disabled={manualProceed.isPending}>Manual pay</Button>
              )}
            </div>
          </Card>
        ))}
      </div>
    </>
  );
}
