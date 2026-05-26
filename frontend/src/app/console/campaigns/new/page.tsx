"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ChevronLeft, Loader2, Send, Users } from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { buildTemplateComponents, templatePlaceholderSlots, type Campaign, type ContactGroup } from "@/lib/campaigns";
import type { TemplateRow } from "@/lib/whatsapp-templates";

type Source = "all" | "groups" | "ids";

export default function NewCampaignPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [source, setSource] = useState<Source>("all");
  const [groupIds, setGroupIds] = useState<string[]>([]);
  const [contactIdsText, setContactIdsText] = useState("");
  const [templateId, setTemplateId] = useState<string>("");
  const [textBody, setTextBody] = useState("");
  const [scheduleAt, setScheduleAt] = useState<string>("");
  const [variables, setVariables] = useState<Record<string, string>>({});
  const [headerMediaUrl, setHeaderMediaUrl] = useState<string>("");

  const templates = useQuery({
    queryKey: ["templates", "APPROVED"],
    queryFn: () => api.get<TemplateRow[]>("/api/v1/templates?status_filter=APPROVED"),
  });
  const groups = useQuery({
    queryKey: ["contact-groups"],
    queryFn: () => api.get<ContactGroup[]>("/api/v1/contacts/groups/list"),
  });

  const selectedTemplate = templates.data?.find((t) => t.id === templateId) ?? null;
  const slots = useMemo(() => templatePlaceholderSlots(selectedTemplate), [selectedTemplate]);

  const contactIds = useMemo(
    () =>
      contactIdsText
        .split(/[\s,]+/)
        .map((s) => s.trim())
        .filter(Boolean),
    [contactIdsText],
  );

  // Re-fetch the target count whenever the source changes.
  const targetCount = useMutation({
    mutationFn: () =>
      api.post<{ count: number }>("/api/v1/campaigns/target-count", {
        all_contacts: source === "all",
        group_ids: source === "groups" ? groupIds : undefined,
        contact_ids: source === "ids" ? contactIds : undefined,
      }),
  });
  useEffect(() => {
    if (source === "groups" && !groupIds.length) return;
    if (source === "ids" && !contactIds.length) return;
    targetCount.mutate();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [source, groupIds.join(","), contactIdsText]);

  const create = useMutation({
    mutationFn: () => {
      const tpl = selectedTemplate;
      const components = tpl ? buildTemplateComponents(tpl, { ...variables, HEADER_MEDIA_URL: headerMediaUrl }) : null;
      return api.post<Campaign>("/api/v1/campaigns", {
        name,
        all_contacts: source === "all",
        group_ids: source === "groups" ? groupIds : undefined,
        contact_ids: source === "ids" ? contactIds : undefined,
        template_id: tpl?.id,
        template_name: tpl?.template_name,
        template_language: tpl?.language,
        template_components: components || undefined,
        message_body: tpl ? undefined : textBody,
        scheduled_at: scheduleAt ? new Date(scheduleAt).toISOString() : undefined,
      });
    },
    onSuccess: (c) => {
      toast.success("Campaign queued");
      router.push(`/console/campaigns/${c.id}`);
    },
    onError: (e: any) => toast.error(e?.detail ?? "Could not create campaign"),
  });

  const ready =
    name.trim() &&
    (source === "all" ||
      (source === "groups" && groupIds.length > 0) ||
      (source === "ids" && contactIds.length > 0)) &&
    (selectedTemplate || textBody.trim());

  return (
    <>
      <PageHeader
        eyebrow="Campaigns"
        title="New campaign"
        description="Pick recipients, choose a template (or write plain text), fill in variables, and schedule."
        actions={
          <Link href="/console/campaigns">
            <Button variant="outline">
              <ChevronLeft className="h-4 w-4" />Back
            </Button>
          </Link>
        }
      />

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,360px)]">
        <Card>
          <CardTitle className="mb-1">Compose</CardTitle>
          <CardDescription className="mb-4">
            Templates need approval from Meta before they can be sent. Use plain text only inside a 24h customer service window.
          </CardDescription>

          <form
            className="space-y-5"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate();
            }}
          >
            <div>
              <Label>Campaign name</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Spring 2026 outreach" required />
            </div>

            <div>
              <Label>Recipients</Label>
              <div className="mt-2 flex gap-3 text-sm">
                {(["all", "groups", "ids"] as const).map((s) => (
                  <label key={s} className="inline-flex items-center gap-1.5">
                    <input type="radio" checked={source === s} onChange={() => setSource(s)} />
                    {s === "all" ? "All contacts" : s === "groups" ? "Specific groups" : "Specific contact IDs"}
                  </label>
                ))}
              </div>
              {source === "groups" && (
                <div className="mt-2 max-h-40 overflow-y-auto rounded-md border border-zinc-200 p-2 dark:border-zinc-800">
                  {groups.data?.map((g) => (
                    <label key={g.id} className="flex cursor-pointer items-center gap-2 px-2 py-1 text-sm hover:bg-zinc-50 dark:hover:bg-zinc-800">
                      <input
                        type="checkbox"
                        checked={groupIds.includes(g.id)}
                        onChange={(e) => {
                          setGroupIds((curr) => (e.target.checked ? [...curr, g.id] : curr.filter((x) => x !== g.id)));
                        }}
                      />
                      {g.name}
                    </label>
                  ))}
                  {!groups.data?.length && <div className="px-2 py-3 text-sm text-zinc-500">No groups yet.</div>}
                </div>
              )}
              {source === "ids" && (
                <textarea
                  className="mt-2 min-h-20 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                  placeholder="Paste contact IDs, comma- or newline-separated"
                  value={contactIdsText}
                  onChange={(e) => setContactIdsText(e.target.value)}
                />
              )}
              <div className="mt-2 inline-flex items-center gap-2 rounded-md bg-zinc-100 px-3 py-1.5 text-xs dark:bg-zinc-800">
                <Users className="h-3.5 w-3.5" />
                {targetCount.isPending ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Counting…
                  </span>
                ) : targetCount.data ? (
                  <span>{targetCount.data.count.toLocaleString()} contacts will receive this campaign</span>
                ) : (
                  <span className="text-zinc-500">Pick a source to see the target count</span>
                )}
              </div>
            </div>

            <div>
              <Label>Template (optional)</Label>
              <select
                className="mt-1 h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                value={templateId}
                onChange={(e) => setTemplateId(e.target.value)}
              >
                <option value="">— No template (plain text only) —</option>
                {templates.data?.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.template_name} · {t.language} · {t.category}
                  </option>
                ))}
              </select>
              {!templates.data?.length && (
                <div className="mt-1 text-xs text-zinc-500">
                  No APPROVED templates yet. <Link className="underline" href="/console/templates">Create one</Link>.
                </div>
              )}
            </div>

            {!selectedTemplate && (
              <div>
                <Label>Text message body</Label>
                <textarea
                  className="mt-1 min-h-24 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                  placeholder="Reminder: only deliverable inside a 24h service window."
                  value={textBody}
                  onChange={(e) => setTextBody(e.target.value)}
                />
              </div>
            )}

            {slots.length > 0 && (
              <div className="space-y-2 rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
                <div className="text-sm font-medium">Variable values</div>
                {slots.map((slot, sidx) =>
                  slot.component === "BUTTON" ? (
                    <div key={`b-${slot.buttonIndex}`}>
                      <Label>URL button #{slot.buttonIndex! + 1} · {`{{1}}`}</Label>
                      <Input
                        value={variables[`BUTTON:${slot.buttonIndex}:1`] || ""}
                        onChange={(e) =>
                          setVariables({ ...variables, [`BUTTON:${slot.buttonIndex}:1`]: e.target.value })
                        }
                      />
                    </div>
                  ) : (
                    Array.from({ length: slot.count }).map((_, i) => (
                      <div key={`${slot.component}-${i}`}>
                        <Label>
                          {slot.component === "HEADER" ? "Header" : "Body"} variable {`{{${i + 1}}}`}
                        </Label>
                        <Input
                          value={variables[`${slot.component}:${i + 1}`] || ""}
                          onChange={(e) =>
                            setVariables({ ...variables, [`${slot.component}:${i + 1}`]: e.target.value })
                          }
                        />
                      </div>
                    ))
                  ),
                )}
                {selectedTemplate?.data?.components?.some(
                  (c: any) => (c.type || "").toUpperCase() === "HEADER" && ["IMAGE", "VIDEO", "DOCUMENT"].includes((c.format || "").toUpperCase()),
                ) && (
                  <div>
                    <Label>Header media URL (public)</Label>
                    <Input
                      value={headerMediaUrl}
                      onChange={(e) => setHeaderMediaUrl(e.target.value)}
                      placeholder="https://yourcdn.com/path/file.jpg"
                    />
                  </div>
                )}
                <div className="text-xs text-zinc-500">
                  Today these are shared across all recipients. Per-contact placeholders will come with contact custom fields.
                </div>
              </div>
            )}

            <div>
              <Label>Schedule (optional)</Label>
              <Input type="datetime-local" value={scheduleAt} onChange={(e) => setScheduleAt(e.target.value)} />
              <div className="mt-1 text-xs text-zinc-500">Leave empty to send as soon as the queue runs.</div>
            </div>

            <div className="flex justify-end border-t border-zinc-200 pt-4 dark:border-zinc-800">
              <Button type="submit" disabled={!ready || create.isPending}>
                <Send className="h-4 w-4" />Queue campaign
              </Button>
            </div>
          </form>
        </Card>

        <Card>
          <CardTitle className="mb-3">Notes</CardTitle>
          <ul className="space-y-2 text-sm text-zinc-600 dark:text-zinc-300">
            <li>· Template campaigns can be sent at any time, but Meta charges per conversation.</li>
            <li>· Plain text can only be sent inside a 24h service window after the contact's last inbound.</li>
            <li>· The queue is drained by an in-process worker (or hit Process queue manually).</li>
            <li>· Status updates (sent → delivered → read) arrive via the Meta webhook.</li>
          </ul>
        </Card>
      </div>
    </>
  );
}
