"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ChevronLeft, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { TemplateRow } from "@/lib/whatsapp-templates";

type AnalyticsPoint = {
  start: number;
  end: number;
  sent?: number;
  delivered?: number;
  read?: number;
  clicked?: Array<{ button_content?: string; count?: number }>;
};

type AnalyticsResponse = {
  template?: TemplateRow;
  configured?: boolean;
  success?: boolean;
  message?: string;
  response?: { data?: Array<{ data_points?: AnalyticsPoint[] }>; paging?: { cursors?: { after?: string } } };
};

function toDateInput(unixSec: number) {
  return new Date(unixSec * 1000).toISOString().slice(0, 10);
}

function fromDateInput(yyyymmdd: string) {
  return Math.floor(new Date(yyyymmdd + "T00:00:00Z").getTime() / 1000);
}

export default function TemplateAnalyticsPage() {
  const params = useParams<{ id: string }>();
  const id = String(params?.id ?? "");
  const now = Math.floor(Date.now() / 1000);
  const monthAgo = now - 30 * 24 * 60 * 60;
  const [start, setStart] = useState(toDateInput(monthAgo));
  const [end, setEnd] = useState(toDateInput(now));
  const [granularity, setGranularity] = useState<"DAILY" | "WEEKLY" | "MONTHLY">("DAILY");
  const [productType, setProductType] = useState<"CLOUD_API" | "MARKETING_MESSAGES_LITE_API">("CLOUD_API");

  const template = useQuery({
    enabled: !!id,
    queryKey: ["template", id],
    queryFn: () => api.get<TemplateRow>(`/api/v1/templates/${id}`),
  });

  const analytics = useMutation({
    mutationFn: () =>
      api.post<AnalyticsResponse>(`/api/v1/templates/${id}/analytics`, {
        start: fromDateInput(start),
        end: fromDateInput(end),
        granularity,
        product_type: productType,
      }),
    onError: (e: any) => toast.error(e?.detail ?? "Could not fetch analytics"),
  });

  const points: AnalyticsPoint[] = useMemo(() => {
    const data = analytics.data?.response?.data ?? [];
    return data.flatMap((row) => row.data_points ?? []);
  }, [analytics.data]);

  const totals = useMemo(() => {
    return points.reduce(
      (acc, p) => ({
        sent: acc.sent + (p.sent ?? 0),
        delivered: acc.delivered + (p.delivered ?? 0),
        read: acc.read + (p.read ?? 0),
        clicked: acc.clicked + (p.clicked?.reduce((s, c) => s + (c.count ?? 0), 0) ?? 0),
      }),
      { sent: 0, delivered: 0, read: 0, clicked: 0 },
    );
  }, [points]);

  const deliveryRate = totals.sent > 0 ? Math.round((totals.delivered / totals.sent) * 100) : 0;
  const readRate = totals.delivered > 0 ? Math.round((totals.read / totals.delivered) * 100) : 0;

  return (
    <>
      <PageHeader
        title={template.data ? `Analytics · ${template.data.template_name}` : "Template analytics"}
        description="Meta exposes analytics per-template. Pick a window and granularity to query."
        actions={
          <Link href="/console/templates">
            <Button variant="outline">
              <ChevronLeft className="h-4 w-4" />Back to templates
            </Button>
          </Link>
        }
      />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,360px)_1fr]">
        <Card>
          <CardTitle className="mb-2">Query</CardTitle>
          <CardDescription className="mb-4">
            Meta supports up to 89 days of history. Daily granularity is most useful for short windows.
          </CardDescription>
          <div className="space-y-3">
            <div>
              <Label>Start date</Label>
              <Input type="date" value={start} onChange={(e) => setStart(e.target.value)} />
            </div>
            <div>
              <Label>End date</Label>
              <Input type="date" value={end} onChange={(e) => setEnd(e.target.value)} />
            </div>
            <div>
              <Label>Granularity</Label>
              <select
                className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                value={granularity}
                onChange={(e) => setGranularity(e.target.value as "DAILY" | "WEEKLY" | "MONTHLY")}
              >
                <option value="DAILY">Daily</option>
                <option value="WEEKLY">Weekly</option>
                <option value="MONTHLY">Monthly</option>
              </select>
            </div>
            <div>
              <Label>Product type</Label>
              <select
                className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                value={productType}
                onChange={(e) => setProductType(e.target.value as "CLOUD_API" | "MARKETING_MESSAGES_LITE_API")}
              >
                <option value="CLOUD_API">Cloud API</option>
                <option value="MARKETING_MESSAGES_LITE_API">Marketing Messages Lite</option>
              </select>
            </div>
            <Button onClick={() => analytics.mutate()} disabled={analytics.isPending}>
              <RefreshCw className="h-4 w-4" />Fetch analytics
            </Button>
          </div>
        </Card>

        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-4">
            {(
              [
                ["Sent", totals.sent],
                ["Delivered", totals.delivered, `${deliveryRate}%`],
                ["Read", totals.read, `${readRate}%`],
                ["Clicked", totals.clicked],
              ] as const
            ).map(([label, value, hint]) => (
              <Card key={label}>
                <div className="text-xs uppercase text-zinc-500">{label}</div>
                <div className="mt-1 text-2xl font-semibold">{value.toLocaleString()}</div>
                {hint && <div className="text-xs text-zinc-500">{hint}</div>}
              </Card>
            ))}
          </div>

          <Card>
            <CardTitle className="mb-3">Per-day breakdown</CardTitle>
            {analytics.isPending && <div className="text-sm text-zinc-500">Loading…</div>}
            {!analytics.isPending && analytics.data?.configured === false && (
              <div className="rounded bg-rose-50 p-3 text-sm text-rose-700">
                Connect WhatsApp Cloud API first in Settings.
              </div>
            )}
            {!analytics.isPending && analytics.data && analytics.data.message === "template_not_yet_on_meta" && (
              <div className="rounded bg-amber-50 p-3 text-sm text-amber-700">
                Template is not yet on Meta — submit it first.
              </div>
            )}
            {!analytics.isPending && points.length > 0 && (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
                    <tr>
                      <th className="py-2">Date range</th>
                      <th>Sent</th>
                      <th>Delivered</th>
                      <th>Read</th>
                      <th>Clicked</th>
                    </tr>
                  </thead>
                  <tbody>
                    {points.map((p, i) => (
                      <tr key={i} className="border-b border-zinc-100 dark:border-zinc-800">
                        <td className="py-2 text-xs text-zinc-500">
                          {new Date(p.start * 1000).toLocaleDateString()} → {new Date(p.end * 1000).toLocaleDateString()}
                        </td>
                        <td>{(p.sent ?? 0).toLocaleString()}</td>
                        <td>{(p.delivered ?? 0).toLocaleString()}</td>
                        <td>{(p.read ?? 0).toLocaleString()}</td>
                        <td>
                          {p.clicked?.length
                            ? p.clicked.map((c, j) => (
                                <div key={j}>
                                  {c.button_content || "(button)"}: {c.count ?? 0}
                                </div>
                              ))
                            : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            {!analytics.isPending && analytics.data?.success && !points.length && (
              <div className="text-sm text-zinc-500">No analytics data for this window.</div>
            )}
            {!analytics.data && !analytics.isPending && (
              <div className="text-sm text-zinc-500">Pick a window and press <em>Fetch analytics</em>.</div>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}
