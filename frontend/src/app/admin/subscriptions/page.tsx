"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";

type Plan = {
  id: string;
  slug: string;
  name: string;
  is_active: boolean;
  is_free: boolean;
  is_popular: boolean;
  trial_days: number;
  monthly_price: string | null;
  yearly_price: string | null;
  currency: string;
  stripe_monthly_price_id: string | null;
  stripe_yearly_price_id: string | null;
};

type Sub = {
  id: number;
  stripe_id: string | null;
  stripe_status: string | null;
  billable_id: string | null;
  ends_at: string | null;
  trial_ends_at: string | null;
  currency: string | null;
  created_at: string;
};

type ManualSub = {
  id: string;
  vendor_id: string;
  plan_id: string;
  status: string;
  amount: string | null;
  currency: string | null;
  txn_reference: string | null;
  payment_method: string | null;
  created_at: string;
};

const emptyPlan = {
  slug: "",
  name: "",
  trial_days: 0,
  monthly_price: "",
  yearly_price: "",
  currency: "USD",
  stripe_monthly_price_id: "",
  stripe_yearly_price_id: "",
  is_active: true,
  is_popular: false,
  is_free: false,
  features: {} as Record<string, unknown>,
};

export default function AdminSubscriptionsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"plans" | "stripe" | "manual">("plans");
  const [draft, setDraft] = useState(emptyPlan);

  const plans = useQuery({ queryKey: ["admin-plans"], queryFn: () => api.get<Plan[]>("/api/v1/admin/plans") });
  const subs = useQuery({ queryKey: ["admin-subs"], queryFn: () => api.get<Sub[]>("/api/v1/admin/subscriptions"), enabled: tab === "stripe" });
  const manual = useQuery({ queryKey: ["admin-manual-subs"], queryFn: () => api.get<ManualSub[]>("/api/v1/admin/manual-subscriptions"), enabled: tab === "manual" });

  const create = useMutation({
    mutationFn: () => api.post("/api/v1/admin/plans", draft),
    onSuccess: () => {
      toast.success("Plan created");
      setDraft(emptyPlan);
      qc.invalidateQueries({ queryKey: ["admin-plans"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Could not create plan"),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/admin/plans/${id}`),
    onSuccess: () => {
      toast.success("Plan deleted");
      qc.invalidateQueries({ queryKey: ["admin-plans"] });
    },
  });

  const updateManual = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => api.put(`/api/v1/admin/manual-subscriptions/${id}/status`, { status }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-manual-subs"] }),
  });

  return (
    <>
      <PageHeader title="Subscriptions" description="Plans, Stripe subscriptions, and manual subscription approvals." />
      <div className="mb-4 flex gap-2">
        {(["plans", "stripe", "manual"] as const).map((k) => (
          <Button key={k} variant={tab === k ? "primary" : "outline"} size="sm" onClick={() => setTab(k)}>
            {k === "plans" ? "Plans" : k === "stripe" ? "Stripe subscriptions" : "Manual subscriptions"}
          </Button>
        ))}
      </div>

      {tab === "plans" && (
        <div className="grid gap-4 xl:grid-cols-[420px_1fr]">
          <Card>
            <CardTitle>New plan</CardTitle>
            <CardDescription>Slugs map to old `lw-plans.php`.</CardDescription>
            <form
              className="mt-4 grid gap-3"
              onSubmit={(e) => {
                e.preventDefault();
                create.mutate();
              }}
            >
              <div><Label>Slug</Label><Input value={draft.slug} onChange={(e) => setDraft({ ...draft, slug: e.target.value })} required /></div>
              <div><Label>Name</Label><Input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} required /></div>
              <div className="grid grid-cols-2 gap-3">
                <div><Label>Monthly price</Label><Input value={draft.monthly_price} onChange={(e) => setDraft({ ...draft, monthly_price: e.target.value })} /></div>
                <div><Label>Yearly price</Label><Input value={draft.yearly_price} onChange={(e) => setDraft({ ...draft, yearly_price: e.target.value })} /></div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div><Label>Currency</Label><Input value={draft.currency} onChange={(e) => setDraft({ ...draft, currency: e.target.value })} /></div>
                <div><Label>Trial days</Label><Input type="number" value={draft.trial_days} onChange={(e) => setDraft({ ...draft, trial_days: Number(e.target.value || 0) })} /></div>
              </div>
              <div><Label>Stripe monthly price ID</Label><Input value={draft.stripe_monthly_price_id} onChange={(e) => setDraft({ ...draft, stripe_monthly_price_id: e.target.value })} /></div>
              <div><Label>Stripe yearly price ID</Label><Input value={draft.stripe_yearly_price_id} onChange={(e) => setDraft({ ...draft, stripe_yearly_price_id: e.target.value })} /></div>
              <Button type="submit" disabled={create.isPending}><Plus className="h-4 w-4" />Add plan</Button>
            </form>
          </Card>
          <Card>
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
                <tr><th className="py-2">Plan</th><th>Slug</th><th>Monthly</th><th>Yearly</th><th>Active</th><th className="text-right">Actions</th></tr>
              </thead>
              <tbody>
                {plans.data?.map((p) => (
                  <tr key={p.id} className="border-b border-zinc-100 dark:border-zinc-800">
                    <td className="py-3 font-medium">{p.name}{p.is_popular ? " · popular" : ""}{p.is_free ? " · free" : ""}</td>
                    <td><code className="text-xs">{p.slug}</code></td>
                    <td>{p.monthly_price ? `${p.currency} ${p.monthly_price}` : "-"}</td>
                    <td>{p.yearly_price ? `${p.currency} ${p.yearly_price}` : "-"}</td>
                    <td>{p.is_active ? "yes" : "no"}</td>
                    <td className="space-x-2 text-right"><Button size="sm" variant="danger" onClick={() => remove.mutate(p.id)}>Delete</Button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {tab === "stripe" && (
        <Card>
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
              <tr><th className="py-2">Stripe ID</th><th>Status</th><th>Vendor</th><th>Ends at</th><th>Created</th></tr>
            </thead>
            <tbody>
              {subs.data?.map((s) => (
                <tr key={s.id} className="border-b border-zinc-100 dark:border-zinc-800">
                  <td className="py-3"><code className="text-xs">{s.stripe_id}</code></td>
                  <td>{s.stripe_status}</td>
                  <td className="text-xs">{s.billable_id}</td>
                  <td>{s.ends_at ? new Date(s.ends_at).toLocaleString() : "-"}</td>
                  <td>{new Date(s.created_at).toLocaleString()}</td>
                </tr>
              ))}
              {!subs.data?.length && <tr><td colSpan={5} className="py-4 text-center text-zinc-400">No Stripe subscriptions yet — webhook will populate.</td></tr>}
            </tbody>
          </table>
        </Card>
      )}

      {tab === "manual" && (
        <Card>
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
              <tr><th className="py-2">Vendor</th><th>Plan</th><th>Status</th><th>Amount</th><th>Method</th><th>Txn ref</th><th className="text-right">Approve</th></tr>
            </thead>
            <tbody>
              {manual.data?.map((m) => (
                <tr key={m.id} className="border-b border-zinc-100 dark:border-zinc-800">
                  <td className="py-3 text-xs">{m.vendor_id}</td>
                  <td>{m.plan_id}</td>
                  <td>{m.status}</td>
                  <td>{m.amount ? `${m.currency} ${m.amount}` : "-"}</td>
                  <td>{m.payment_method}</td>
                  <td>{m.txn_reference}</td>
                  <td className="space-x-2 text-right">
                    <Button size="sm" variant="outline" onClick={() => updateManual.mutate({ id: m.id, status: "active" })}>Approve</Button>
                    <Button size="sm" variant="danger" onClick={() => updateManual.mutate({ id: m.id, status: "rejected" })}>Reject</Button>
                  </td>
                </tr>
              ))}
              {!manual.data?.length && <tr><td colSpan={7} className="py-4 text-center text-zinc-400">No manual subscriptions yet.</td></tr>}
            </tbody>
          </table>
        </Card>
      )}
    </>
  );
}
