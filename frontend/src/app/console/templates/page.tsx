"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BarChart3,
  Edit,
  ExternalLink,
  FileText,
  Filter,
  Plus,
  RefreshCw,
  Search,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { SkeletonTable } from "@/components/ui/skeleton";
import { Tooltip } from "@/components/ui/tooltip";
import { templateBodyText, type TemplateRow } from "@/lib/whatsapp-templates";

type DatatableResponse = { items: TemplateRow[]; total: number; page: number; per_page: number };

export default function TemplatesPage() {
  const qc = useQueryClient();
  const [page, setPage] = useState(1);
  const [q, setQ] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("");
  const perPage = 25;

  const templates = useQuery({
    queryKey: ["templates-datatable", page, q, statusFilter],
    queryFn: () =>
      api.get<DatatableResponse>(
        `/api/v1/templates/datatable?page=${page}&per_page=${perPage}` +
          (q ? `&q=${encodeURIComponent(q)}` : "") +
          (statusFilter ? `&status_filter=${statusFilter}` : ""),
      ),
  });

  const sync = useMutation({
    mutationFn: () =>
      api.post<{ configured: boolean; synced?: number; pruned?: number; message?: string }>(
        "/api/v1/templates/sync",
      ),
    onSuccess: (result) => {
      if (!result.configured) toast.error(result.message ?? "Connect WhatsApp Cloud API in Settings first.");
      else toast.success(`Synced ${result.synced ?? 0} templates · pruned ${result.pruned ?? 0}`);
      qc.invalidateQueries({ queryKey: ["templates-datatable"] });
      qc.invalidateQueries({ queryKey: ["templates"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Sync failed"),
  });

  const submit = useMutation({
    mutationFn: (templateId: string) =>
      api.post<{
        configured?: boolean;
        success?: boolean;
        message?: string;
        response?: { error?: { message?: string } };
      }>(`/api/v1/templates/${templateId}/submit-to-meta`),
    onSuccess: (result) => {
      if (result.configured === false) toast.error(result.message ?? "Meta credentials are missing in Settings.");
      else if (!result.success) toast.error(result.response?.error?.message ?? "Meta rejected the template.");
      else toast.success("Submitted to Meta for review");
      qc.invalidateQueries({ queryKey: ["templates-datatable"] });
    },
  });

  const remove = useMutation({
    mutationFn: ({ id, deleteOnMeta }: { id: string; deleteOnMeta: boolean }) =>
      api.delete<void>(`/api/v1/templates/${id}?delete_on_meta=${deleteOnMeta}`),
    onSuccess: () => {
      toast.success("Template deleted");
      qc.invalidateQueries({ queryKey: ["templates-datatable"] });
    },
  });

  const items = templates.data?.items ?? [];
  const total = templates.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / perPage));
  const isEmpty = !templates.isLoading && items.length === 0 && !q && !statusFilter;

  return (
    <>
      <PageHeader
        eyebrow="WhatsApp"
        title="Message templates"
        description="Build approved templates that you can send any time — without waiting for a customer to message first."
        actions={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => sync.mutate()} loading={sync.isPending} loadingText="Syncing…">
              <RefreshCw className="h-4 w-4" />Sync from Meta
            </Button>
            <Link href="/console/templates/new">
              <Button variant="gradient">
                <Plus className="h-4 w-4" />New template
              </Button>
            </Link>
          </div>
        }
      />

      <Card padding="md">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <div className="flex-1 min-w-[240px] max-w-md">
            <Input
              startIcon={<Search className="h-4 w-4" />}
              placeholder="Search name, category, language…"
              value={q}
              onChange={(e) => {
                setPage(1);
                setQ(e.target.value);
              }}
            />
          </div>
          <Select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
            className="w-44"
          >
            <option value="">All statuses</option>
            <option value="APPROVED">APPROVED</option>
            <option value="PENDING">PENDING</option>
            <option value="REJECTED">REJECTED</option>
            <option value="IN_APPEAL">IN APPEAL</option>
            <option value="LOCAL">Drafts</option>
          </Select>
          <div className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-3 py-1 text-xs font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
            <Filter className="h-3 w-3" /> {total} {total === 1 ? "template" : "templates"}
          </div>
        </div>

        {templates.isLoading && <SkeletonTable rows={6} />}

        {!templates.isLoading && isEmpty && (
          <EmptyState
            icon={<FileText className="h-7 w-7" />}
            title="No templates yet"
            description="Templates need Meta approval before they can be sent in campaigns. Start by drafting one."
            action={
              <Link href="/console/templates/new">
                <Button variant="gradient">
                  <Sparkles className="h-4 w-4" />Create your first template
                </Button>
              </Link>
            }
          />
        )}

        {!templates.isLoading && items.length > 0 && (
          <div className="overflow-x-auto scroll-thin">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 text-[11px] uppercase tracking-wider text-zinc-500 dark:border-zinc-800">
                <tr>
                  <th className="py-3 font-semibold">Name</th>
                  <th className="font-semibold">Lang</th>
                  <th className="font-semibold">Category</th>
                  <th className="font-semibold">Status</th>
                  <th className="font-semibold">Body preview</th>
                  <th className="font-semibold">Updated</th>
                  <th className="text-right font-semibold">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-soft">
                {items.map((template) => {
                  const onMeta = !!template.data?.template_id;
                  return (
                    <tr
                      key={template.id}
                      className="group/row align-top transition-colors hover:bg-zinc-50 dark:hover:bg-zinc-800/40"
                    >
                      <td className="py-3.5">
                        <Link
                          href={`/console/templates/${template.id}/edit`}
                          className="font-medium text-zinc-900 hover:text-brand-600 dark:text-zinc-100 dark:hover:text-brand-300"
                        >
                          {template.template_name}
                        </Link>
                      </td>
                      <td className="py-3.5">
                        <code className="rounded bg-zinc-100 px-1.5 py-0.5 text-[11px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                          {template.language}
                        </code>
                      </td>
                      <td className="py-3.5 text-zinc-600 dark:text-zinc-300">{template.category}</td>
                      <td className="py-3.5">
                        <StatusBadge status={template.status} />
                        {template.rejected_reason && (
                          <div className="mt-1 max-w-xs text-xs text-rose-600">{template.rejected_reason}</div>
                        )}
                      </td>
                      <td className="max-w-md py-3.5 text-zinc-600 dark:text-zinc-300">
                        <div className="line-clamp-2 text-[13px]">{templateBodyText(template) || "—"}</div>
                      </td>
                      <td className="py-3.5 text-xs text-zinc-500">
                        {template.updated_at ? new Date(template.updated_at).toLocaleDateString() : "—"}
                      </td>
                      <td className="py-3 text-right">
                        <div className="row-actions inline-flex items-center gap-1">
                          <Tooltip label="Edit">
                            <Link href={`/console/templates/${template.id}/edit`}>
                              <Button size="sm" variant="outline">
                                <Edit className="h-3.5 w-3.5" />
                              </Button>
                            </Link>
                          </Tooltip>
                          <Tooltip label={onMeta ? "Re-submit to Meta" : "Submit to Meta"}>
                            <Button
                              size="sm"
                              variant="soft"
                              loading={submit.isPending}
                              onClick={() => submit.mutate(template.id)}
                            >
                              <Send className="h-3.5 w-3.5" />
                            </Button>
                          </Tooltip>
                          {onMeta && (
                            <Tooltip label="Analytics">
                              <Link href={`/console/templates/${template.id}/analytics`}>
                                <Button size="sm" variant="outline">
                                  <BarChart3 className="h-3.5 w-3.5" />
                                </Button>
                              </Link>
                            </Tooltip>
                          )}
                          <Tooltip label="Delete">
                            <Button
                              size="sm"
                              variant="danger"
                              onClick={() => {
                                if (!confirm(`Delete "${template.template_name}"?`)) return;
                                remove.mutate({ id: template.id, deleteOnMeta: onMeta });
                              }}
                              loading={remove.isPending}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </Tooltip>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {!templates.isLoading && items.length === 0 && (q || statusFilter) && (
          <EmptyState
            icon={<Search className="h-7 w-7" />}
            title="No matches"
            description="Try a different search term or clear the status filter."
            action={
              <Button
                variant="outline"
                onClick={() => {
                  setQ("");
                  setStatusFilter("");
                  setPage(1);
                }}
              >
                Clear filters
              </Button>
            }
          />
        )}

        {totalPages > 1 && (
          <div className="mt-4 flex items-center justify-between border-t border-zinc-200 pt-4 text-sm dark:border-zinc-800">
            <div className="text-zinc-500">
              Page {page} of {totalPages}
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Previous
              </Button>
              <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                Next
              </Button>
            </div>
          </div>
        )}

        <div className="mt-4 flex items-center gap-1.5 text-xs text-zinc-500">
          <Sparkles className="h-3.5 w-3.5 text-brand-500" />
          Templates need Meta approval before they can be sent. After submitting, Meta usually reviews within a few minutes.
          <a
            className="inline-flex items-center gap-1 ml-auto text-brand-600 hover:underline"
            href="https://developers.facebook.com/docs/whatsapp/message-templates/guidelines"
            target="_blank"
            rel="noopener noreferrer"
          >
            Guidelines <ExternalLink className="h-3 w-3" />
          </a>
        </div>
      </Card>
    </>
  );
}
