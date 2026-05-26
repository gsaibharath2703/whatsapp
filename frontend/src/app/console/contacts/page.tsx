"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  Ban,
  Check,
  Download,
  Filter,
  MessageSquare,
  Pencil,
  Plus,
  Search,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { api, apiBaseUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import { Tabs } from "@/components/ui/tabs";
import { Tooltip } from "@/components/ui/tooltip";
import { EmptyState } from "@/components/ui/empty-state";
import { SkeletonTable } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";

// ---------- types ----------

type Contact = {
  id: string;
  name: string;
  first_name: string | null;
  last_name: string | null;
  email: string | null;
  phone: string | null;
  wa_id: string | null;
  unread_messages_count: number;
  disable_ai_bot: number;
  assigned_user_id?: string | null;
  data: Record<string, any>;
};
type ContactList = { items: Contact[]; total: number; page: number; page_size: number };

type Group = { id: string; name: string };
type LabelRow = { id: string; name: string; color: string | null };
type CustomField = { id: string; field_name: string; field_key: string; field_type: string };
type FilterOptions = {
  groups: Group[];
  labels: LabelRow[];
  custom_fields: CustomField[];
  saved_filters: Array<{ id: string; name: string; filter_data: Record<string, any> }>;
};

type Tab = "all" | "groups" | "labels" | "fields";

// ---------- main ----------

export default function ContactsPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<Tab>("all");

  return (
    <>
      <PageHeader
        eyebrow="Audience"
        title="Contacts"
        description="Your customers' contacts, organized by groups, labels, and custom fields."
      />
      <div className="mb-4">
        <Tabs
          value={tab}
          onChange={(t) => setTab(t)}
          items={[
            { key: "all", label: "All contacts" },
            { key: "groups", label: "Groups" },
            { key: "labels", label: "Labels" },
            { key: "fields", label: "Custom fields" },
          ]}
        />
      </div>

      {tab === "all" && <AllContactsTab onJump={(t) => setTab(t)} />}
      {tab === "groups" && <GroupsTab />}
      {tab === "labels" && <LabelsTab />}
      {tab === "fields" && <CustomFieldsTab />}
    </>
  );
}

// ---------- All Contacts ----------

function AllContactsTab({ onJump }: { onJump: (t: Tab) => void }) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [groupId, setGroupId] = useState<string>("");
  const [labelId, setLabelId] = useState<string>("");
  const [blocked, setBlocked] = useState<"" | "true" | "false">("");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState<Contact | null>(null);
  const [creating, setCreating] = useState(false);
  const perPage = 25;

  const options = useQuery({
    queryKey: ["contact-filter-options"],
    queryFn: () => api.get<FilterOptions>("/api/v1/contacts/filter-options"),
  });

  const queryPath = useMemo(() => {
    const params = new URLSearchParams();
    params.set("page", String(page));
    params.set("page_size", String(perPage));
    if (search) params.set("search", search);
    if (groupId) params.set("group_id", groupId);
    if (labelId) params.set("label_id", labelId);
    if (blocked) params.set("blocked", blocked);
    return `/api/v1/contacts?${params.toString()}`;
  }, [search, page, groupId, labelId, blocked]);

  const contacts = useQuery({
    queryKey: ["contacts", queryPath],
    queryFn: () => api.get<ContactList>(queryPath),
  });

  // Reset selection on page/filter change.
  useEffect(() => {
    setSelected(new Set());
  }, [queryPath]);

  const toggleAi = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/contacts/${id}/toggle-ai-bot`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["contacts"] }),
  });
  const block = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/contacts/${id}/block`),
    onSuccess: () => {
      toast.success("Contact blocked");
      qc.invalidateQueries({ queryKey: ["contacts"] });
    },
  });
  const unblock = useMutation({
    mutationFn: (id: string) => api.post(`/api/v1/contacts/${id}/unblock`),
    onSuccess: () => {
      toast.success("Contact unblocked");
      qc.invalidateQueries({ queryKey: ["contacts"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/contacts/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["contacts"] }),
  });
  const bulkDelete = useMutation({
    mutationFn: (ids: string[]) => api.post<{ deleted: number }>("/api/v1/contacts/bulk-delete", { ids }),
    onSuccess: (r) => {
      toast.success(`Deleted ${r.deleted} contacts`);
      setSelected(new Set());
      qc.invalidateQueries({ queryKey: ["contacts"] });
    },
  });
  const bulkAssign = useMutation({
    mutationFn: ({ ids, group_ids }: { ids: string[]; group_ids: string[] }) =>
      api.post<{ contacts: number; groups: number }>("/api/v1/contacts/bulk-assign-groups", {
        contact_ids: ids,
        group_ids,
      }),
    onSuccess: (r) => toast.success(`Assigned ${r.contacts} contacts to ${r.groups} groups`),
  });

  async function importFile(file: File | null) {
    if (!file) return;
    const fd = new FormData();
    fd.set("file", file);
    try {
      const result = await api.upload<{ imported: number; skipped: number; total: number }>(
        "/api/v1/contacts/import",
        fd,
      );
      toast.success(`Imported ${result.imported} / ${result.total} rows (skipped ${result.skipped})`);
      qc.invalidateQueries({ queryKey: ["contacts"] });
    } catch (e: any) {
      toast.error(e?.detail ?? "Import failed");
    }
  }

  async function exportCsv() {
    const token = typeof window !== "undefined" ? localStorage.getItem("access_token") : null;
    const res = await fetch(`${apiBaseUrl()}/api/v1/contacts/export/csv`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return toast.error("Export failed");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "contacts.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  const items = contacts.data?.items ?? [];
  const total = contacts.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / perPage));
  const allSelectedOnPage = items.length > 0 && items.every((c) => selected.has(c.id));

  return (
    <div className="grid gap-4 xl:grid-cols-[260px_1fr]">
      <Card>
        <CardTitle className="mb-3 flex items-center gap-2">
          <Filter className="h-4 w-4" />Filters
        </CardTitle>
        <div className="space-y-3">
          <div>
            <Label>Group</Label>
            <select
              className="mt-1 h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
              value={groupId}
              onChange={(e) => {
                setPage(1);
                setGroupId(e.target.value);
              }}
            >
              <option value="">— Any —</option>
              {options.data?.groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <Label>Label</Label>
            <select
              className="mt-1 h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
              value={labelId}
              onChange={(e) => {
                setPage(1);
                setLabelId(e.target.value);
              }}
            >
              <option value="">— Any —</option>
              {options.data?.labels.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <Label>Blocked</Label>
            <select
              className="mt-1 h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
              value={blocked}
              onChange={(e) => {
                setPage(1);
                setBlocked(e.target.value as "" | "true" | "false");
              }}
            >
              <option value="">— Any —</option>
              <option value="true">Blocked only</option>
              <option value="false">Not blocked</option>
            </select>
          </div>
          {(groupId || labelId || blocked || search) && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setGroupId("");
                setLabelId("");
                setBlocked("");
                setSearch("");
                setPage(1);
              }}
            >
              <X className="h-3.5 w-3.5" />Clear filters
            </Button>
          )}
        </div>
      </Card>

      <Card padding="md">
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <div className="flex-1 min-w-[260px] max-w-md">
            <Input
              startIcon={<Search className="h-4 w-4" />}
              placeholder="Search by name, email, phone, WhatsApp ID…"
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
            />
          </div>
          <Button variant="gradient" onClick={() => setCreating(true)}>
            <Plus className="h-4 w-4" />Add contact
          </Button>
          <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-zinc-300 bg-white px-3 text-sm font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900">
            <Upload className="h-4 w-4" />Import
            <input
              type="file"
              accept=".csv,.xlsx,.xls"
              className="hidden"
              onChange={(e) => {
                importFile(e.target.files?.[0] ?? null);
                e.target.value = "";
              }}
            />
          </label>
          <Button variant="outline" onClick={exportCsv}>
            <Download className="h-4 w-4" />Export CSV
          </Button>
        </div>

        {selected.size > 0 && (
          <div className="mb-3 flex flex-wrap items-center gap-2 rounded-md bg-amber-50 px-3 py-2 text-sm dark:bg-amber-950">
            <strong>{selected.size}</strong> selected
            <select
              className="h-8 rounded border border-amber-300 bg-white px-2 text-xs dark:border-amber-700 dark:bg-zinc-900"
              onChange={(e) => {
                const gid = e.target.value;
                e.target.value = "";
                if (!gid) return;
                bulkAssign.mutate({ ids: Array.from(selected), group_ids: [gid] });
              }}
            >
              <option value="">Assign to group…</option>
              {options.data?.groups.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name}
                </option>
              ))}
            </select>
            <Button
              size="sm"
              variant="danger"
              onClick={() => {
                if (!confirm(`Delete ${selected.size} contacts?`)) return;
                bulkDelete.mutate(Array.from(selected));
              }}
            >
              <Trash2 className="h-3.5 w-3.5" />Delete selected
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
              Clear
            </Button>
          </div>
        )}

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
              <tr>
                <th className="py-2">
                  <input
                    type="checkbox"
                    checked={allSelectedOnPage}
                    onChange={(e) => {
                      if (e.target.checked) setSelected(new Set([...selected, ...items.map((c) => c.id)]));
                      else {
                        const next = new Set(selected);
                        items.forEach((c) => next.delete(c.id));
                        setSelected(next);
                      }
                    }}
                  />
                </th>
                <th>Contact</th>
                <th>Phone / WA ID</th>
                <th>Email</th>
                <th>Unread</th>
                <th>AI bot</th>
                <th>Blocked</th>
                <th className="text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {contacts.isLoading && (
                <tr>
                  <td colSpan={8} className="py-2">
                    <SkeletonTable rows={6} />
                  </td>
                </tr>
              )}
              {!contacts.isLoading && items.length === 0 && (
                <tr>
                  <td colSpan={8}>
                    <EmptyState
                      icon={<Search className="h-7 w-7" />}
                      title={search || groupId || labelId || blocked ? "No contacts match" : "No contacts yet"}
                      description={
                        search || groupId || labelId || blocked
                          ? "Adjust filters or clear them to see all contacts."
                          : "Add your first contact or import a CSV to get started."
                      }
                      action={
                        !(search || groupId || labelId || blocked) ? (
                          <Button variant="gradient" onClick={() => setCreating(true)}>
                            <Plus className="h-4 w-4" />Add contact
                          </Button>
                        ) : undefined
                      }
                    />
                  </td>
                </tr>
              )}
              {items.map((c) => {
                const isBlocked = !!c.data?.blocked;
                return (
                  <tr key={c.id} className="border-b border-zinc-100 dark:border-zinc-800">
                    <td className="py-3">
                      <input
                        type="checkbox"
                        checked={selected.has(c.id)}
                        onChange={(e) => {
                          const next = new Set(selected);
                          if (e.target.checked) next.add(c.id);
                          else next.delete(c.id);
                          setSelected(next);
                        }}
                      />
                    </td>
                    <td className="py-3 font-medium">{c.name || "—"}</td>
                    <td className="py-3 text-xs">{c.phone || c.wa_id}</td>
                    <td className="py-3 text-xs">{c.email || "—"}</td>
                    <td className="py-3">{c.unread_messages_count}</td>
                    <td className="py-3">{c.disable_ai_bot ? "Off" : "On"}</td>
                    <td className="py-3">
                      {isBlocked ? <Badge tone="danger" dot>Blocked</Badge> : <span className="text-zinc-400">—</span>}
                    </td>
                    <td className="space-x-1 py-3 text-right">
                      <Link href={`/console/chat?contact=${c.id}`} title="Open chat">
                        <Button size="sm" variant="outline">
                          <MessageSquare className="h-3.5 w-3.5" />
                        </Button>
                      </Link>
                      <Button size="sm" variant="outline" title="AI bot" onClick={() => toggleAi.mutate(c.id)}>
                        <Check className={`h-3.5 w-3.5 ${c.disable_ai_bot ? "text-zinc-400" : "text-emerald-600"}`} />
                      </Button>
                      {isBlocked ? (
                        <Button size="sm" variant="outline" title="Unblock" onClick={() => unblock.mutate(c.id)}>
                          <Check className="h-3.5 w-3.5" />
                        </Button>
                      ) : (
                        <Button size="sm" variant="outline" title="Block" onClick={() => block.mutate(c.id)}>
                          <Ban className="h-3.5 w-3.5" />
                        </Button>
                      )}
                      <Button size="sm" variant="outline" title="Edit" onClick={() => setEditing(c)}>
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        title="Delete"
                        onClick={() => {
                          if (!confirm(`Delete ${c.name}?`)) return;
                          remove.mutate(c.id);
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        <div className="mt-3 flex items-center justify-between text-sm">
          <div className="text-zinc-500">{total.toLocaleString()} contacts total</div>
          {totalPages > 1 && (
            <div className="flex gap-2">
              <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Previous
              </Button>
              <span className="self-center text-zinc-500">
                Page {page} of {totalPages}
              </span>
              <Button size="sm" variant="outline" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                Next
              </Button>
            </div>
          )}
        </div>

        {!options.data?.groups.length && (
          <div className="mt-4 rounded-md bg-zinc-50 p-3 text-sm dark:bg-zinc-800">
            <strong>Tip:</strong> create groups and labels in the <button className="underline" onClick={() => onJump("groups")}>Groups</button> /{" "}
            <button className="underline" onClick={() => onJump("labels")}>Labels</button> tabs to organize contacts.
          </div>
        )}
      </Card>

      {creating && <ContactFormDrawer mode="create" onClose={() => setCreating(false)} />}
      {editing && <ContactFormDrawer mode="edit" contact={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

// ---------- Create / edit drawer ----------

function ContactFormDrawer({
  mode,
  contact,
  onClose,
}: {
  mode: "create" | "edit";
  contact?: Contact;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    first_name: contact?.first_name || "",
    last_name: contact?.last_name || "",
    email: contact?.email || "",
    phone: contact?.phone || "",
    wa_id: contact?.wa_id || "",
  });

  const save = useMutation({
    mutationFn: () =>
      mode === "create"
        ? api.post("/api/v1/contacts", { ...form, wa_id: form.wa_id || form.phone })
        : api.put(`/api/v1/contacts/${contact!.id}`, form),
    onSuccess: () => {
      toast.success(mode === "create" ? "Contact added" : "Contact updated");
      qc.invalidateQueries({ queryKey: ["contacts"] });
      onClose();
    },
    onError: (e: any) => toast.error(e?.detail ?? "Save failed"),
  });

  return (
    <div className="fixed inset-0 z-50 flex items-end justify-end bg-black/30">
      <div className="h-full w-full max-w-md overflow-y-auto bg-white p-6 shadow-xl dark:bg-zinc-900">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-semibold">{mode === "create" ? "Add contact" : "Edit contact"}</h3>
          <button onClick={onClose} className="text-zinc-500 hover:text-zinc-700">
            <X className="h-5 w-5" />
          </button>
        </div>
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <Label>First name</Label>
              <Input value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
            </div>
            <div>
              <Label>Last name</Label>
              <Input value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
            </div>
          </div>
          <div>
            <Label>Email</Label>
            <Input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <Label>Phone (with country code)</Label>
            <Input
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              placeholder="+919999999999"
            />
          </div>
          <div>
            <Label>WhatsApp ID (defaults to phone)</Label>
            <Input value={form.wa_id} onChange={(e) => setForm({ ...form, wa_id: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={save.isPending}>
              {mode === "create" ? "Add contact" : "Save"}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ---------- Groups tab ----------

function GroupsTab() {
  const qc = useQueryClient();
  const [name, setName] = useState("");
  const [editing, setEditing] = useState<{ id: string; name: string } | null>(null);
  const groups = useQuery({
    queryKey: ["groups-full"],
    queryFn: () => api.get<Array<Group & { description?: string; archived?: boolean; total_contacts?: number }>>("/api/v1/contacts/groups/list"),
  });
  const create = useMutation({
    mutationFn: () => api.post("/api/v1/contacts/groups", { name }),
    onSuccess: () => {
      toast.success("Group created");
      setName("");
      qc.invalidateQueries({ queryKey: ["groups-full"] });
    },
  });
  const rename = useMutation({
    mutationFn: ({ id, n }: { id: string; n: string }) => api.put(`/api/v1/contacts/groups/${id}`, { name: n }),
    onSuccess: () => {
      toast.success("Group renamed");
      setEditing(null);
      qc.invalidateQueries({ queryKey: ["groups-full"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/contacts/groups/${id}`),
    onSuccess: () => {
      toast.success("Group deleted");
      qc.invalidateQueries({ queryKey: ["groups-full"] });
    },
  });

  return (
    <Card>
      <CardTitle className="mb-2">Groups</CardTitle>
      <CardDescription className="mb-4">
        Groups are used to target campaigns. Adding a contact to a group is a bulk operation in the All contacts tab.
      </CardDescription>

      <form
        className="mb-4 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (name.trim()) create.mutate();
        }}
      >
        <Input placeholder="New group name" value={name} onChange={(e) => setName(e.target.value)} className="max-w-sm" />
        <Button type="submit" disabled={!name.trim() || create.isPending}>
          <Plus className="h-4 w-4" />Add group
        </Button>
      </form>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
            <tr>
              <th className="py-2">Name</th>
              <th>Contacts</th>
              <th className="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {groups.data?.map((g) => (
              <tr key={g.id} className="border-b border-zinc-100 dark:border-zinc-800">
                <td className="py-3 font-medium">
                  {editing?.id === g.id ? (
                    <div className="flex gap-2">
                      <Input
                        value={editing.name}
                        onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                        className="max-w-sm"
                      />
                      <Button size="sm" onClick={() => rename.mutate({ id: g.id, n: editing.name })}>
                        Save
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                        Cancel
                      </Button>
                    </div>
                  ) : (
                    g.name
                  )}
                </td>
                <td className="py-3 text-zinc-500">{g.total_contacts ?? "—"}</td>
                <td className="space-x-1 py-3 text-right">
                  <Button size="sm" variant="outline" onClick={() => setEditing({ id: g.id, name: g.name })}>
                    <Pencil className="h-3.5 w-3.5" />
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => {
                      if (!confirm(`Delete group "${g.name}"?`)) return;
                      remove.mutate(g.id);
                    }}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </td>
              </tr>
            ))}
            {!groups.data?.length && !groups.isLoading && (
              <tr>
                <td colSpan={3} className="py-6 text-center text-zinc-500">
                  No groups yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}

// ---------- Labels tab ----------

function LabelsTab() {
  const qc = useQueryClient();
  const [form, setForm] = useState({ name: "", color: "#3b82f6" });
  const [editing, setEditing] = useState<LabelRow | null>(null);
  const labels = useQuery({
    queryKey: ["labels-full"],
    queryFn: () => api.get<LabelRow[]>("/api/v1/contacts/labels/list"),
  });
  const create = useMutation({
    mutationFn: () => api.post("/api/v1/contacts/labels", form),
    onSuccess: () => {
      toast.success("Label created");
      setForm({ name: "", color: "#3b82f6" });
      qc.invalidateQueries({ queryKey: ["labels-full"] });
    },
  });
  const update = useMutation({
    mutationFn: (l: LabelRow) => api.put(`/api/v1/contacts/labels/${l.id}`, { name: l.name, color: l.color }),
    onSuccess: () => {
      toast.success("Label updated");
      setEditing(null);
      qc.invalidateQueries({ queryKey: ["labels-full"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/contacts/labels/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["labels-full"] }),
  });

  return (
    <Card>
      <CardTitle className="mb-2">Labels</CardTitle>
      <CardDescription className="mb-4">Lightweight tags. Multiple labels per contact.</CardDescription>

      <form
        className="mb-4 flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (form.name.trim()) create.mutate();
        }}
      >
        <div>
          <Label>Name</Label>
          <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="max-w-xs" />
        </div>
        <div>
          <Label>Color</Label>
          <input
            type="color"
            value={form.color}
            onChange={(e) => setForm({ ...form, color: e.target.value })}
            className="h-10 w-16 cursor-pointer rounded-lg border border-zinc-300 dark:border-zinc-700"
          />
        </div>
        <Button type="submit" disabled={!form.name.trim() || create.isPending}>
          <Plus className="h-4 w-4" />Add label
        </Button>
      </form>

      <div className="grid gap-2">
        {labels.data?.map((l) => (
          <div key={l.id} className="flex items-center gap-3 rounded-md border border-zinc-200 px-3 py-2 dark:border-zinc-800">
            {editing?.id === l.id ? (
              <>
                <input
                  type="color"
                  value={editing.color || "#3b82f6"}
                  onChange={(e) => setEditing({ ...editing, color: e.target.value })}
                  className="h-8 w-12 cursor-pointer rounded border border-zinc-300 dark:border-zinc-700"
                />
                <Input
                  value={editing.name}
                  onChange={(e) => setEditing({ ...editing, name: e.target.value })}
                  className="max-w-sm"
                />
                <Button size="sm" onClick={() => update.mutate(editing)}>
                  Save
                </Button>
                <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                  Cancel
                </Button>
              </>
            ) : (
              <>
                <span className="inline-block h-4 w-4 rounded-full" style={{ background: l.color || "#3b82f6" }} />
                <span className="flex-1 font-medium">{l.name}</span>
                <Button size="sm" variant="outline" onClick={() => setEditing(l)}>
                  <Pencil className="h-3.5 w-3.5" />
                </Button>
                <Button
                  size="sm"
                  variant="danger"
                  onClick={() => {
                    if (!confirm(`Delete label "${l.name}"?`)) return;
                    remove.mutate(l.id);
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </>
            )}
          </div>
        ))}
        {!labels.data?.length && <div className="rounded-md border border-dashed border-zinc-300 p-6 text-center text-zinc-500">No labels yet.</div>}
      </div>
    </Card>
  );
}

// ---------- Custom Fields tab ----------

function CustomFieldsTab() {
  const qc = useQueryClient();
  const [form, setForm] = useState({ field_name: "", field_key: "", field_type: "text" });
  const [editing, setEditing] = useState<CustomField | null>(null);
  const fields = useQuery({
    queryKey: ["custom-fields"],
    queryFn: () => api.get<CustomField[]>("/api/v1/contacts/custom-fields/list"),
  });
  const create = useMutation({
    mutationFn: () => api.post("/api/v1/contacts/custom-fields", form),
    onSuccess: () => {
      toast.success("Custom field added");
      setForm({ field_name: "", field_key: "", field_type: "text" });
      qc.invalidateQueries({ queryKey: ["custom-fields"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Failed"),
  });
  const update = useMutation({
    mutationFn: (f: CustomField) =>
      api.put(`/api/v1/contacts/custom-fields/${f.id}`, {
        field_name: f.field_name,
        field_key: f.field_key,
        field_type: f.field_type,
      }),
    onSuccess: () => {
      toast.success("Field updated");
      setEditing(null);
      qc.invalidateQueries({ queryKey: ["custom-fields"] });
    },
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/contacts/custom-fields/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["custom-fields"] }),
  });

  return (
    <Card>
      <CardTitle className="mb-2">Custom fields</CardTitle>
      <CardDescription className="mb-4">
        Define free-form attributes per contact. Available as variables in templates and campaigns later.
      </CardDescription>

      <form
        className="mb-4 grid gap-2 sm:grid-cols-[1fr_1fr_160px_auto]"
        onSubmit={(e) => {
          e.preventDefault();
          if (form.field_name.trim()) create.mutate();
        }}
      >
        <div>
          <Label>Display name</Label>
          <Input value={form.field_name} onChange={(e) => setForm({ ...form, field_name: e.target.value })} />
        </div>
        <div>
          <Label>Key (snake_case)</Label>
          <Input
            value={form.field_key}
            onChange={(e) => setForm({ ...form, field_key: e.target.value.replace(/[^a-z0-9_]/gi, "_").toLowerCase() })}
            placeholder="auto from name if blank"
          />
        </div>
        <div>
          <Label>Type</Label>
          <select
            className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            value={form.field_type}
            onChange={(e) => setForm({ ...form, field_type: e.target.value })}
          >
            <option value="text">Text</option>
            <option value="number">Number</option>
            <option value="date">Date</option>
            <option value="email">Email</option>
            <option value="url">URL</option>
          </select>
        </div>
        <div className="flex items-end">
          <Button type="submit" disabled={!form.field_name.trim() || create.isPending}>
            <Plus className="h-4 w-4" />Add
          </Button>
        </div>
      </form>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
            <tr>
              <th className="py-2">Name</th>
              <th>Key</th>
              <th>Type</th>
              <th className="text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {fields.data?.map((f) => (
              <tr key={f.id} className="border-b border-zinc-100 dark:border-zinc-800">
                <td className="py-3">
                  {editing?.id === f.id ? (
                    <Input value={editing.field_name} onChange={(e) => setEditing({ ...editing, field_name: e.target.value })} />
                  ) : (
                    f.field_name
                  )}
                </td>
                <td className="py-3 font-mono text-xs">{f.field_key}</td>
                <td className="py-3">{f.field_type}</td>
                <td className="space-x-1 py-3 text-right">
                  {editing?.id === f.id ? (
                    <>
                      <Button size="sm" onClick={() => update.mutate(editing)}>
                        Save
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>
                        Cancel
                      </Button>
                    </>
                  ) : (
                    <>
                      <Button size="sm" variant="outline" onClick={() => setEditing(f)}>
                        <Pencil className="h-3.5 w-3.5" />
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => {
                          if (!confirm(`Delete field "${f.field_name}"? Existing values stay on contacts.`)) return;
                          remove.mutate(f.id);
                        }}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {!fields.data?.length && !fields.isLoading && (
              <tr>
                <td colSpan={4} className="py-6 text-center text-zinc-500">
                  No custom fields yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Card>
  );
}
