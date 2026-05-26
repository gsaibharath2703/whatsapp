"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  Ban,
  CheckCircle2,
  ChevronLeft,
  Clock,
  Download,
  Inbox,
  Play,
  RefreshCw,
  RotateCcw,
  Users,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { api, apiBaseUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { StatCard } from "@/components/ui/stat-card";
import { Tabs } from "@/components/ui/tabs";
import { Tooltip } from "@/components/ui/tooltip";
import { CAMPAIGN_STATUS, type Campaign } from "@/lib/campaigns";

type LogTab = "queue" | "executed" | "expired";

interface QueueRow {
  id: string;
  contact_id: string;
  status: number;
  scheduled_at: string | null;
  retries: number | null;
}

interface ExecutedRow {
  id: string;
  contact_id: string;
  status: string;
  messaged_at: string | null;
  message_type: string | null;
}

export default function CampaignStatusPage() {
  const params = useParams<{ id: string }>();
  const id = String(params?.id ?? "");
  const qc = useQueryClient();
  const [tab, setTab] = useState<LogTab>("queue");

  const status = useQuery({
    enabled: !!id,
    queryKey: ["campaign-status", id],
    queryFn: () => api.get<Campaign>(`/api/v1/campaigns/${id}/status`),
    refetchInterval: 8000,
  });

  const logs = useQuery({
    enabled: !!id,
    queryKey: ["campaign-logs", id, tab],
    queryFn: () => api.get<Array<QueueRow | ExecutedRow>>(`/api/v1/campaigns/${id}/logs?type=${tab}&page=1&page_size=100`),
    refetchInterval: 12000,
  });

  const processQueue = useMutation({
    mutationFn: () => api.post<{ processed?: number }>("/api/v1/campaigns/process-queue?limit=50"),
    onSuccess: (r) => {
      toast.success(`Processed ${r.processed ?? 0}`);
      qc.invalidateQueries({ queryKey: ["campaign-status", id] });
      qc.invalidateQueries({ queryKey: ["campaign-logs", id] });
    },
  });
  const requeueFailed = useMutation({
    mutationFn: () => api.post<{ requeued: number }>(`/api/v1/campaigns/${id}/requeue-failed`),
    onSuccess: (r) => {
      toast.success(`Requeued ${r.requeued} failed`);
      qc.invalidateQueries({ queryKey: ["campaign-status", id] });
      qc.invalidateQueries({ queryKey: ["campaign-logs", id] });
    },
  });
  const archive = useMutation({
    mutationFn: () => api.post(`/api/v1/campaigns/${id}/archive`),
    onSuccess: () => {
      toast.success("Archived");
      qc.invalidateQueries({ queryKey: ["campaign-status", id] });
    },
  });
  const unarchive = useMutation({
    mutationFn: () => api.post(`/api/v1/campaigns/${id}/unarchive`),
    onSuccess: () => {
      toast.success("Unarchived");
      qc.invalidateQueries({ queryKey: ["campaign-status", id] });
    },
  });
  const abort = useMutation({
    mutationFn: () => api.post(`/api/v1/campaigns/${id}/abort`),
    onSuccess: () => {
      toast.success("Aborted");
      qc.invalidateQueries({ queryKey: ["campaign-status", id] });
    },
  });

  function downloadReport() {
    const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
    if (!token) return;
    fetch(`${apiBaseUrl()}/api/v1/campaigns/${id}/report?type=${tab}`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(async (res) => {
        if (!res.ok) throw new Error(await res.text());
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `campaign-${id}-${tab}.csv`;
        a.click();
        URL.revokeObjectURL(url);
      })
      .catch((e) => toast.error(`Could not download: ${String(e)}`));
  }

  const badge = status.data ? CAMPAIGN_STATUS[status.data.status] : null;
  const totals = {
    total: Number(status.data?.data?.total_contacts ?? 0),
    queued: status.data?.queued ?? 0,
    sent: status.data?.sent ?? 0,
    failed: status.data?.failed ?? 0,
    expired: status.data?.expired ?? 0,
  };
  const statusTone =
    status.data?.status === 1
      ? "success"
      : status.data?.status === 3
        ? "warning"
        : status.data?.status === 5
          ? "muted"
          : status.data?.status === 9
            ? "danger"
            : "neutral";
  const deliveryRate = totals.total > 0 ? Math.round((totals.sent / totals.total) * 100) : 0;

  return (
    <>
      <PageHeader
        title={status.data ? status.data.name : "Campaign"}
        description={
          status.data?.data?.template_name
            ? `Template: ${status.data.data.template_name} · ${status.data.data.template_language ?? ""}`
            : status.data?.data?.message_body
              ? `Text only`
              : ""
        }
        actions={
          <div className="flex gap-2">
            <Link href="/console/campaigns">
              <Button variant="outline">
                <ChevronLeft className="h-4 w-4" />Back
              </Button>
            </Link>
            <Button variant="outline" onClick={() => processQueue.mutate()} disabled={processQueue.isPending}>
              <Play className="h-4 w-4" />Process queue
            </Button>
            <Button variant="outline" onClick={() => requeueFailed.mutate()} disabled={requeueFailed.isPending}>
              <RotateCcw className="h-4 w-4" />Requeue failed
            </Button>
            {status.data?.status === 3 && (
              <Button variant="danger" onClick={() => confirm("Abort campaign?") && abort.mutate()}>
                <Ban className="h-4 w-4" />Abort
              </Button>
            )}
            {status.data?.status === 5 ? (
              <Button variant="outline" onClick={() => unarchive.mutate()}>
                <ArchiveRestore className="h-4 w-4" />Unarchive
              </Button>
            ) : (
              status.data?.status !== 3 && (
                <Button variant="outline" onClick={() => archive.mutate()}>
                  <Archive className="h-4 w-4" />Archive
                </Button>
              )
            )}
          </div>
        }
      />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Card padding="md">
          <div className="text-xs uppercase tracking-wider text-zinc-500">Status</div>
          <div className="mt-2">
            {badge ? (
              <Badge tone={statusTone as any} dot pulse={status.data?.status === 3}>
                {badge.label}
              </Badge>
            ) : (
              <span className="text-sm text-zinc-500">—</span>
            )}
          </div>
          {status.data?.scheduled_at && (
            <div className="mt-2 text-xs text-zinc-500">{new Date(status.data.scheduled_at).toLocaleString()}</div>
          )}
        </Card>
        <StatCard label="Recipients" tone="brand" icon={<Users className="h-5 w-5" />} value={totals.total.toLocaleString()} />
        <StatCard label="In queue" tone="warning" icon={<Inbox className="h-5 w-5" />} value={totals.queued.toLocaleString()} />
        <StatCard
          label="Sent"
          tone="success"
          icon={<CheckCircle2 className="h-5 w-5" />}
          value={totals.sent.toLocaleString()}
          hint={`${deliveryRate}% delivered`}
        />
        <StatCard
          label="Failed / Expired"
          tone="danger"
          icon={<XCircle className="h-5 w-5" />}
          value={
            <>
              {totals.failed.toLocaleString()} <span className="text-base text-zinc-400">/</span> {totals.expired.toLocaleString()}
            </>
          }
        />
      </div>

      <Card className="mt-4" padding="md">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <Tabs
            value={tab}
            onChange={(t) => setTab(t)}
            items={[
              { key: "queue", label: "In queue", icon: <Clock className="h-3.5 w-3.5" /> },
              { key: "executed", label: "Executed", icon: <CheckCircle2 className="h-3.5 w-3.5" /> },
              { key: "expired", label: "Expired", icon: <XCircle className="h-3.5 w-3.5" /> },
            ]}
            variant="segment"
          />
          <div className="flex gap-2">
            <Tooltip label="Refresh">
              <Button size="sm" variant="outline" onClick={() => qc.invalidateQueries({ queryKey: ["campaign-logs", id] })}>
                <RefreshCw className="h-3.5 w-3.5" />Refresh
              </Button>
            </Tooltip>
            <Button size="sm" variant="outline" onClick={downloadReport}>
              <Download className="h-3.5 w-3.5" />Download CSV
            </Button>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
              {tab === "executed" ? (
                <tr>
                  <th className="py-2">Contact</th>
                  <th>Status</th>
                  <th>Type</th>
                  <th>Sent at</th>
                </tr>
              ) : (
                <tr>
                  <th className="py-2">Contact</th>
                  <th>Status</th>
                  <th>Scheduled</th>
                  <th>Retries</th>
                </tr>
              )}
            </thead>
            <tbody>
              {logs.data?.map((row: any) => (
                <tr key={row.id} className="border-b border-zinc-100 dark:border-zinc-800">
                  <td className="py-2 font-mono text-xs">{row.contact_id?.slice(0, 8)}</td>
                  {tab === "executed" ? (
                    <>
                      <td>{row.status}</td>
                      <td className="text-xs">{row.message_type ?? "—"}</td>
                      <td className="text-xs">{row.messaged_at ? new Date(row.messaged_at).toLocaleString() : "—"}</td>
                    </>
                  ) : (
                    <>
                      <td>{row.status}</td>
                      <td className="text-xs">{row.scheduled_at ? new Date(row.scheduled_at).toLocaleString() : "—"}</td>
                      <td>{row.retries ?? 0}</td>
                    </>
                  )}
                </tr>
              ))}
              {!logs.data?.length && !logs.isLoading && (
                <tr>
                  <td colSpan={4} className="py-6 text-center text-zinc-500">
                    No rows in this tab.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
