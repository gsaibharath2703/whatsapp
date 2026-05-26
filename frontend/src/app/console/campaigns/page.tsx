"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  BarChart3,
  Ban,
  Megaphone,
  Play,
  Plus,
  Send,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Tabs } from "@/components/ui/tabs";
import { Tooltip } from "@/components/ui/tooltip";
import { EmptyState } from "@/components/ui/empty-state";
import { SkeletonTable } from "@/components/ui/skeleton";
import { CAMPAIGN_STATUS, type Campaign } from "@/lib/campaigns";

export default function CampaignsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"active" | "archived">("active");

  const campaigns = useQuery({
    queryKey: ["campaigns", tab],
    queryFn: () =>
      api
        .get<Campaign[]>(tab === "archived" ? "/api/v1/campaigns?status_filter=5" : "/api/v1/campaigns")
        .then((arr) => (tab === "active" ? arr.filter((c) => c.status !== 5) : arr)),
  });

  const processQueue = useMutation({
    mutationFn: () => api.post<{ processed?: number }>("/api/v1/campaigns/process-queue?limit=50"),
    onSuccess: (r) => {
      toast.success(`Queue processed (${r.processed ?? 0} attempted)`);
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Process failed"),
  });

  const archive = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/campaigns/${id}/archive`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });
  const unarchive = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/campaigns/${id}/unarchive`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
  });
  const abort = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/campaigns/${id}/abort`),
    onSuccess: () => {
      toast.success("Campaign aborted");
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/campaigns/${id}`),
    onSuccess: () => {
      toast.success("Campaign deleted");
      qc.invalidateQueries({ queryKey: ["campaigns"] });
    },
  });

  const items = campaigns.data ?? [];

  return (
    <>
      <PageHeader
        eyebrow="Outreach"
        title="Campaigns"
        description="Send approved templates or text messages to groups of contacts on a schedule."
        actions={
          <div className="flex gap-2">
            <Tooltip label="Drain the queue now">
              <Button variant="outline" onClick={() => processQueue.mutate()} loading={processQueue.isPending} loadingText="Processing…">
                <Play className="h-4 w-4" />Process queue
              </Button>
            </Tooltip>
            <Link href="/console/campaigns/new">
              <Button variant="gradient">
                <Plus className="h-4 w-4" />New campaign
              </Button>
            </Link>
          </div>
        }
      />

      <Card padding="md">
        <Tabs
          value={tab}
          onChange={(t) => setTab(t)}
          variant="underline"
          items={[
            { key: "active", label: "Active" },
            { key: "archived", label: "Archived" },
          ]}
        />

        {campaigns.isLoading ? (
          <div className="mt-4">
            <SkeletonTable rows={5} />
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={<Megaphone className="h-7 w-7" />}
            title={tab === "active" ? "No active campaigns" : "No archived campaigns"}
            description={
              tab === "active"
                ? "Create your first campaign to send WhatsApp messages to many contacts at once."
                : "Archived campaigns will appear here. Archive an active one from its detail page."
            }
            action={
              tab === "active" ? (
                <Link href="/console/campaigns/new">
                  <Button variant="gradient">
                    <Send className="h-4 w-4" />Compose campaign
                  </Button>
                </Link>
              ) : undefined
            }
          />
        ) : (
          <div className="mt-4 overflow-x-auto scroll-thin">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 text-[11px] uppercase tracking-wider text-zinc-500 dark:border-zinc-800">
                <tr>
                  <th className="py-3 font-semibold">Title</th>
                  <th className="font-semibold">Template</th>
                  <th className="font-semibold">Status</th>
                  <th className="font-semibold">Recipients</th>
                  <th className="font-semibold">Schedule</th>
                  <th className="font-semibold">Created</th>
                  <th className="text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-soft">
                {items.map((c) => {
                  const meta = CAMPAIGN_STATUS[c.status] ?? { label: String(c.status), cls: "bg-zinc-100 text-zinc-600" };
                  const tone =
                    c.status === 1
                      ? "success"
                      : c.status === 3
                        ? "warning"
                        : c.status === 5
                          ? "muted"
                          : c.status === 9
                            ? "danger"
                            : "neutral";
                  const isArchived = c.status === 5;
                  return (
                    <tr
                      key={c.id}
                      className="group/row align-top transition-colors hover:bg-zinc-50 dark:hover:bg-zinc-800/40"
                    >
                      <td className="py-3.5">
                        <Link
                          href={`/console/campaigns/${c.id}`}
                          className="font-medium text-zinc-900 hover:text-brand-600 dark:text-zinc-100 dark:hover:text-brand-300"
                        >
                          {c.name}
                        </Link>
                      </td>
                      <td className="py-3.5 text-zinc-600 dark:text-zinc-300">
                        {c.data?.template_name ? (
                          <span>
                            {c.data.template_name}
                            <span className="ml-1 text-xs text-zinc-500">({c.data.template_language})</span>
                          </span>
                        ) : (
                          <span className="text-xs text-zinc-500">Text-only</span>
                        )}
                      </td>
                      <td className="py-3.5">
                        <Badge tone={tone as any} dot>
                          {meta.label}
                        </Badge>
                      </td>
                      <td className="py-3.5 font-medium text-zinc-700 dark:text-zinc-300">
                        {(c.data?.total_contacts ?? 0).toLocaleString?.() ?? "—"}
                      </td>
                      <td className="py-3.5 text-xs text-zinc-500">
                        {c.scheduled_at ? new Date(c.scheduled_at).toLocaleString() : "Instant"}
                      </td>
                      <td className="py-3.5 text-xs text-zinc-500">
                        {c.created_at ? new Date(c.created_at).toLocaleDateString() : ""}
                      </td>
                      <td className="py-3 text-right">
                        <div className="row-actions inline-flex items-center gap-1">
                          <Tooltip label="Open status">
                            <Link href={`/console/campaigns/${c.id}`}>
                              <Button size="sm" variant="outline">
                                <BarChart3 className="h-3.5 w-3.5" />
                              </Button>
                            </Link>
                          </Tooltip>
                          {!isArchived && c.status === 3 && (
                            <Tooltip label="Abort">
                              <Button
                                size="sm"
                                variant="danger"
                                onClick={() => {
                                  if (!confirm(`Abort "${c.name}"?`)) return;
                                  abort.mutate(c.id);
                                }}
                              >
                                <Ban className="h-3.5 w-3.5" />
                              </Button>
                            </Tooltip>
                          )}
                          {isArchived ? (
                            <Tooltip label="Unarchive">
                              <Button size="sm" variant="outline" onClick={() => unarchive.mutate(c.id)}>
                                <ArchiveRestore className="h-3.5 w-3.5" />
                              </Button>
                            </Tooltip>
                          ) : (
                            c.status !== 3 && (
                              <Tooltip label="Archive">
                                <Button size="sm" variant="outline" onClick={() => archive.mutate(c.id)}>
                                  <Archive className="h-3.5 w-3.5" />
                                </Button>
                              </Tooltip>
                            )
                          )}
                          {(c.status === 1 || c.status === 5) && (
                            <Tooltip label="Delete">
                              <Button
                                size="sm"
                                variant="danger"
                                onClick={() => {
                                  if (!confirm(`Delete "${c.name}"? This is permanent.`)) return;
                                  remove.mutate(c.id);
                                }}
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            </Tooltip>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}
