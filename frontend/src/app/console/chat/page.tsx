"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Bot,
  Check,
  CheckCheck,
  ChevronRight,
  FileText,
  Paperclip,
  Search,
  Send,
  Trash2,
  UserPlus,
} from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { api, apiBaseUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Label as FormLabel, Textarea } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { Tooltip } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { openVendorRealtime } from "@/lib/realtime";

type ChatContact = {
  id: string;
  name: string;
  phone: string | null;
  wa_id: string | null;
  unread_messages_count: number;
  disable_ai_bot?: number;
  assigned_user_id?: string | null;
  data?: { notes?: string; blocked?: boolean };
};

type Message = {
  id: string;
  is_incoming_message: boolean;
  status: string;
  message_type: string;
  message_body: string | null;
  messaged_at: string | null;
  data?: Record<string, any>;
};

type Me = { vendor_id: string | null; id: string };
type Template = { id: string; template_name: string; language: string | null; status: string | null };
type TeamMember = { id: string; name: string; email: string };
type LabelRow = { id: string; name: string; color: string | null };

export default function ChatPage() {
  const qc = useQueryClient();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [filter, setFilter] = useState<"all" | "unread">("all");
  const [search, setSearch] = useState("");
  const [showDetails, setShowDetails] = useState(true);
  const wsRef = useRef<WebSocket | null>(null);

  const me = useQuery({ queryKey: ["me"], queryFn: () => api.get<Me>("/api/v1/auth/me") });
  const contacts = useQuery({
    queryKey: ["chat-contacts"],
    queryFn: () => api.get<ChatContact[]>("/api/v1/chat/contacts"),
  });
  const templates = useQuery({
    queryKey: ["templates", "APPROVED"],
    queryFn: () => api.get<Template[]>("/api/v1/templates?status_filter=APPROVED"),
  });
  const teamMembers = useQuery({
    queryKey: ["users-list"],
    queryFn: () => api.get<TeamMember[]>("/api/v1/users"),
  });
  const labels = useQuery({
    queryKey: ["labels-full"],
    queryFn: () => api.get<LabelRow[]>("/api/v1/contacts/labels/list"),
  });

  const filteredContacts = useMemo(() => {
    const list = contacts.data ?? [];
    return list
      .filter((c) => (filter === "unread" ? c.unread_messages_count > 0 : true))
      .filter((c) => {
        if (!search.trim()) return true;
        const q = search.toLowerCase();
        return (
          c.name?.toLowerCase().includes(q) ||
          c.phone?.toLowerCase().includes(q) ||
          c.wa_id?.toLowerCase().includes(q)
        );
      });
  }, [contacts.data, filter, search]);

  const selected = useMemo(
    () => filteredContacts.find((c) => c.id === selectedId) ?? filteredContacts[0],
    [filteredContacts, selectedId],
  );

  const messages = useQuery({
    queryKey: ["chat-messages", selected?.id],
    queryFn: () => api.get<Message[]>(`/api/v1/chat/${selected?.id}/messages`),
    enabled: Boolean(selected?.id),
  });

  const contactLabels = useQuery({
    enabled: !!selected?.id,
    queryKey: ["chat-labels", selected?.id],
    queryFn: () => api.get<LabelRow[]>(`/api/v1/chat/${selected?.id}/labels`),
  });

  // ---- send actions ----
  const sendText = useMutation({
    mutationFn: () => api.post(`/api/v1/chat/${selected?.id}/send-text`, { body: draft }),
    onSuccess: () => {
      setDraft("");
      qc.invalidateQueries({ queryKey: ["chat-messages", selected?.id] });
      qc.invalidateQueries({ queryKey: ["chat-contacts"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Send failed"),
  });

  const sendTemplate = useMutation({
    mutationFn: (tpl: Template) =>
      api.post(`/api/v1/chat/${selected?.id}/send-template`, {
        template_name: tpl.template_name,
        language: tpl.language ?? "en_US",
      }),
    onSuccess: () => {
      toast.success("Template send queued");
      qc.invalidateQueries({ queryKey: ["chat-messages", selected?.id] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Template send failed"),
  });

  async function uploadMedia(file: File | null, kind: string) {
    if (!file || !selected?.id) return;
    // Upload to vendor media storage, then send by link.
    const fd = new FormData();
    fd.set("file", file);
    try {
      const upload = await api.upload<{ url?: string; configured?: boolean; message?: string }>(
        "/api/v1/media/vendor/upload",
        fd,
      );
      const url = upload.url;
      if (!url) {
        toast.error("Upload did not return a URL");
        return;
      }
      await api.post(`/api/v1/chat/${selected.id}/send-media`, { kind, link: url, filename: file.name });
      toast.success("Media sent");
      qc.invalidateQueries({ queryKey: ["chat-messages", selected.id] });
    } catch (e: any) {
      toast.error(e?.detail ?? "Media upload failed");
    }
  }

  const markRead = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/chat/${id}/mark-read`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat-contacts"] }),
  });
  const toggleAi = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/contacts/${id}/toggle-ai-bot`),
    onSuccess: () => {
      toast.success("AI bot toggled");
      qc.invalidateQueries({ queryKey: ["chat-contacts"] });
    },
  });
  const updateNotes = useMutation({
    mutationFn: (notes: string) => api.put(`/api/v1/chat/${selected?.id}/notes`, { notes }),
    onSuccess: () => {
      toast.success("Notes saved");
      qc.invalidateQueries({ queryKey: ["chat-contacts"] });
    },
  });
  const assignUser = useMutation({
    mutationFn: (user_id: string | null) =>
      api.put(`/api/v1/chat/${selected?.id}/assign-user`, { user_id }),
    onSuccess: () => {
      toast.success("Assignment updated");
      qc.invalidateQueries({ queryKey: ["chat-contacts"] });
    },
  });
  const setLabels = useMutation({
    mutationFn: (label_ids: string[]) => api.post(`/api/v1/chat/${selected?.id}/labels`, { label_ids }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["chat-labels", selected?.id] }),
  });
  const clearHistory = useMutation({
    mutationFn: () => api.delete(`/api/v1/chat/${selected?.id}/history`),
    onSuccess: () => {
      toast.success("History cleared");
      qc.invalidateQueries({ queryKey: ["chat-messages", selected?.id] });
    },
  });

  // ---- side effects ----
  useEffect(() => {
    if (selected) markRead.mutate(selected.id);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected?.id]);

  useEffect(() => {
    if (!me.data?.vendor_id) return;
    const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
    if (!token) return;
    const ws = openVendorRealtime({
      vendorId: me.data.vendor_id,
      token,
      onEvent: (evt) => {
        if (evt.type === "message.sent" || evt.type === "webhook.received" || evt.type === "message.incoming") {
          qc.invalidateQueries({ queryKey: ["chat-contacts"] });
          qc.invalidateQueries({ queryKey: ["chat-messages"] });
        }
      },
    });
    wsRef.current = ws;
    return () => {
      ws.close();
    };
  }, [me.data?.vendor_id, qc]);

  // Auto-scroll to bottom of message pane on new messages.
  const paneRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (paneRef.current) paneRef.current.scrollTop = paneRef.current.scrollHeight;
  }, [messages.data?.length]);

  const totalUnread = useMemo(
    () => (contacts.data ?? []).reduce((acc, c) => acc + (c.unread_messages_count || 0), 0),
    [contacts.data],
  );

  return (
    <>
      <PageHeader
        eyebrow="Inbox"
        title="Chat"
        description="Shared WhatsApp inbox — assign threads, tag conversations, send media, send templates."
        actions={totalUnread > 0 ? <Badge tone="danger" dot pulse>{totalUnread} unread</Badge> : undefined}
      />
      <div
        className={cn(
          "grid min-h-[680px] gap-4",
          showDetails ? "lg:grid-cols-[280px_minmax(0,1fr)_280px]" : "lg:grid-cols-[280px_minmax(0,1fr)]",
        )}
      >
        {/* contacts list */}
        <Card className="flex flex-col p-0">
          <div className="space-y-2 border-b border-zinc-200 p-3 dark:border-zinc-800">
            <div className="flex gap-1 text-xs">
              {(["all", "unread"] as const).map((f) => (
                <button
                  key={f}
                  onClick={() => setFilter(f)}
                  className={cn(
                    "rounded-full px-3 py-1",
                    filter === f
                      ? "bg-brand-100 text-brand-700 dark:bg-brand-900/40 dark:text-brand-300"
                      : "text-zinc-500 hover:text-zinc-700",
                  )}
                >
                  {f === "all" ? "All" : `Unread (${totalUnread})`}
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2">
              <Search className="h-4 w-4 text-zinc-400" />
              <Input
                placeholder="Search…"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="h-8 text-sm"
              />
            </div>
          </div>
          <div className="flex-1 overflow-y-auto">
            {filteredContacts.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelectedId(c.id)}
                className={cn(
                  "flex w-full items-center justify-between border-b border-zinc-100 px-4 py-3 text-left text-sm hover:bg-zinc-50 dark:border-zinc-800 dark:hover:bg-zinc-800",
                  selected?.id === c.id && "bg-brand-50 text-brand-700 dark:bg-brand-900/30",
                )}
              >
                <span>
                  <span className="block font-medium">{c.name}</span>
                  <span className="text-xs text-zinc-500">{c.phone || c.wa_id}</span>
                </span>
                {c.unread_messages_count > 0 && (
                  <span className="rounded-full bg-brand-500 px-2 py-0.5 text-xs text-white">
                    {c.unread_messages_count}
                  </span>
                )}
              </button>
            ))}
            {!filteredContacts.length && !contacts.isLoading && (
              <div className="p-6 text-center text-sm text-zinc-500">
                {search ? "No matches." : "No conversations yet."}
              </div>
            )}
          </div>
        </Card>

        {/* conversation pane */}
        <Card className="flex min-h-[680px] flex-col p-0">
          <div className="flex items-center justify-between border-b border-zinc-200 p-4 dark:border-zinc-800">
            <div>
              <div className="font-semibold">{selected?.name ?? "Pick a contact"}</div>
              <div className="text-xs text-zinc-500">{selected?.phone || selected?.wa_id}</div>
            </div>
            {selected && (
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant={selected.disable_ai_bot ? "outline" : "secondary"}
                  onClick={() => toggleAi.mutate(selected.id)}
                  title="Toggle AI bot for this conversation"
                >
                  <Bot className="h-3.5 w-3.5" />
                  AI {selected.disable_ai_bot ? "Off" : "On"}
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    if (!confirm("Clear chat history for this contact?")) return;
                    clearHistory.mutate();
                  }}
                  title="Clear history"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => setShowDetails((s) => !s)}
                  title={showDetails ? "Hide details" : "Show details"}
                >
                  <ChevronRight className={cn("h-4 w-4 transition", showDetails && "rotate-180")} />
                </Button>
              </div>
            )}
          </div>

          <div
            ref={paneRef}
            className="flex-1 space-y-2 overflow-y-auto scroll-thin p-4"
            style={{
              backgroundColor: "#e5ddd5",
              backgroundImage:
                "radial-gradient(rgba(0,0,0,0.06) 1px, transparent 1px), radial-gradient(rgba(0,0,0,0.04) 1px, transparent 1px)",
              backgroundSize: "28px 28px, 32px 32px",
              backgroundPosition: "0 0, 14px 14px",
            }}
          >
            {messages.data?.map((m, idx) => {
              const prev = messages.data![idx - 1];
              const groupStart = !prev || prev.is_incoming_message !== m.is_incoming_message;
              return (
                <div
                  key={m.id}
                  className={cn(
                    "flex animate-fade-in-up",
                    m.is_incoming_message ? "justify-start" : "justify-end",
                    groupStart ? "mt-3" : "mt-0.5",
                  )}
                  style={{ animationDelay: `${Math.min(idx * 10, 200)}ms` }}
                >
                  <div
                    className={cn(
                      "relative max-w-[72%] rounded-2xl px-3 py-2 text-sm shadow-soft",
                      m.is_incoming_message
                        ? "bg-white text-zinc-900 dark:bg-zinc-800 dark:text-zinc-100"
                        : "bg-[#dcf8c6] text-zinc-900 dark:bg-brand-600 dark:text-white",
                      groupStart && (m.is_incoming_message ? "rounded-tl-md" : "rounded-tr-md"),
                    )}
                  >
                    <div className="whitespace-pre-wrap break-words leading-snug">{m.message_body || `[${m.message_type}]`}</div>
                    <div
                      className={cn(
                        "mt-1 flex items-center justify-end gap-1 text-[10px]",
                        m.is_incoming_message ? "text-zinc-500" : "text-zinc-600 dark:text-brand-50",
                      )}
                    >
                      <span>{m.messaged_at ? new Date(m.messaged_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}</span>
                      {!m.is_incoming_message && <StatusTick status={m.status} />}
                    </div>
                  </div>
                </div>
              );
            })}
            {messages.data && messages.data.length === 0 && (
              <div className="flex h-full items-center justify-center">
                <div className="rounded-2xl bg-white/80 p-6 text-center text-sm text-zinc-500 shadow-soft backdrop-blur dark:bg-zinc-900/80">
                  No messages yet. Send the first message below.
                </div>
              </div>
            )}
          </div>

          <div className="space-y-2 border-t border-zinc-200 p-4 dark:border-zinc-800">
            <form
              className="flex gap-2"
              onSubmit={(e) => {
                e.preventDefault();
                if (draft.trim() && selected?.id) sendText.mutate();
              }}
            >
              <Input
                placeholder="Type a WhatsApp message…"
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                disabled={!selected}
              />
              <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-zinc-300 px-3 text-sm hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800">
                <Paperclip className="h-4 w-4" />
                <input
                  type="file"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (!f) return;
                    const kind =
                      f.type.startsWith("image/")
                        ? "image"
                        : f.type.startsWith("video/")
                          ? "video"
                          : f.type.startsWith("audio/")
                            ? "audio"
                            : "document";
                    uploadMedia(f, kind);
                    e.target.value = "";
                  }}
                />
              </label>
              <Button type="submit" disabled={!selected || sendText.isPending}>
                <Send className="h-4 w-4" />Send
              </Button>
            </form>
            <details className="text-xs text-zinc-500">
              <summary className="cursor-pointer">Send template</summary>
              <div className="mt-2 flex flex-wrap gap-2">
                {(templates.data ?? []).slice(0, 12).map((tpl) => (
                  <Button
                    key={tpl.id}
                    size="sm"
                    variant="outline"
                    onClick={() => sendTemplate.mutate(tpl)}
                    disabled={!selected || sendTemplate.isPending}
                  >
                    <FileText className="h-3.5 w-3.5" />
                    {tpl.template_name}
                  </Button>
                ))}
                {!templates.data?.length && <span>No APPROVED templates yet.</span>}
              </div>
            </details>
          </div>
        </Card>

        {/* details panel */}
        {showDetails && selected && (
          <DetailsPanel
            contact={selected}
            teamMembers={teamMembers.data ?? []}
            labels={labels.data ?? []}
            currentLabels={contactLabels.data ?? []}
            onSaveNotes={(notes) => updateNotes.mutate(notes)}
            onAssign={(uid) => assignUser.mutate(uid)}
            onSetLabels={(ids) => setLabels.mutate(ids)}
          />
        )}
      </div>
    </>
  );
}

function StatusTick({ status }: { status: string }) {
  if (status === "read") return <CheckCheck className="h-3.5 w-3.5 text-sky-500" />;
  if (status === "delivered") return <CheckCheck className="h-3.5 w-3.5 text-zinc-500" />;
  if (status === "sent") return <Check className="h-3.5 w-3.5 text-zinc-500" />;
  if (status === "failed") return <span className="text-rose-500">!</span>;
  return null;
}

function DetailsPanel({
  contact,
  teamMembers,
  labels,
  currentLabels,
  onSaveNotes,
  onAssign,
  onSetLabels,
}: {
  contact: ChatContact;
  teamMembers: TeamMember[];
  labels: LabelRow[];
  currentLabels: LabelRow[];
  onSaveNotes: (notes: string) => void;
  onAssign: (uid: string | null) => void;
  onSetLabels: (ids: string[]) => void;
}) {
  const [notes, setNotes] = useState(contact.data?.notes ?? "");
  useEffect(() => {
    setNotes(contact.data?.notes ?? "");
  }, [contact.id, contact.data?.notes]);
  const currentIds = new Set(currentLabels.map((l) => l.id));

  return (
    <Card className="space-y-5">
      <div>
        <div className="text-xs uppercase tracking-wide text-zinc-500">Contact</div>
        <div className="mt-1 font-semibold">{contact.name}</div>
        <div className="text-xs text-zinc-500">{contact.phone || contact.wa_id}</div>
      </div>

      <div>
        <FormLabel>Assigned to</FormLabel>
        <select
          className="mt-1 h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
          value={contact.assigned_user_id ?? ""}
          onChange={(e) => onAssign(e.target.value || null)}
        >
          <option value="">Unassigned</option>
          {teamMembers.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name || m.email}
            </option>
          ))}
        </select>
      </div>

      <div>
        <FormLabel>Labels</FormLabel>
        <div className="mt-2 flex flex-wrap gap-2">
          {labels.map((l) => {
            const on = currentIds.has(l.id);
            return (
              <button
                key={l.id}
                onClick={() => {
                  const next = on
                    ? [...currentIds].filter((id) => id !== l.id)
                    : [...currentIds, l.id];
                  onSetLabels(next);
                }}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs",
                  on ? "ring-2 ring-offset-1" : "ring-1 ring-zinc-200 dark:ring-zinc-800",
                )}
                style={on ? { background: l.color ?? "#3b82f6", color: "white" } : {}}
              >
                {!on && <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: l.color ?? "#3b82f6" }} />}
                {l.name}
              </button>
            );
          })}
          {!labels.length && <span className="text-xs text-zinc-500">No labels yet — define some in the Contacts tab.</span>}
        </div>
      </div>

      <div>
        <FormLabel>Internal notes</FormLabel>
        <div className="text-xs text-zinc-500">Not visible to the customer.</div>
        <Textarea className="mt-1" value={notes} onChange={(e) => setNotes(e.target.value)} />
        <Button size="sm" className="mt-2" onClick={() => onSaveNotes(notes)}>
          Save notes
        </Button>
      </div>
    </Card>
  );
}
