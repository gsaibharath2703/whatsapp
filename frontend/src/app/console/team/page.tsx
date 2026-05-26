"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Plus } from "lucide-react";
import { api, saveTokens } from "@/lib/api";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";

type Member = {
  id: string;
  first_name: string | null;
  last_name: string | null;
  username: string | null;
  email: string;
  mobile: string | null;
  status: number;
  created_at: string;
};

const empty = { first_name: "", last_name: "", email: "", username: "", mobile: "", password: "" };

export default function TeamPage() {
  const qc = useQueryClient();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(empty);
  const { data, isLoading } = useQuery({ queryKey: ["team-members"], queryFn: () => api.get<Member[]>("/api/v1/users") });

  const create = useMutation({
    mutationFn: () => api.post("/api/v1/users", form),
    onSuccess: () => {
      toast.success("Member added");
      setForm(empty);
      setOpen(false);
      qc.invalidateQueries({ queryKey: ["team-members"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Could not add member"),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/users/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["team-members"] }),
  });

  async function loginAs(userId: string) {
    try {
      const data = await api.post<{ access_token: string; refresh_token: string }>(`/api/v1/users/${userId}/login-as`);
      saveTokens(data.access_token, data.refresh_token);
      router.push("/console");
    } catch (e: any) {
      toast.error(e?.detail ?? "Could not impersonate");
    }
  }

  return (
    <>
      <PageHeader
        title="Team Members"
        description="Users with access to this vendor workspace."
        actions={<Button onClick={() => setOpen((v) => !v)}><Plus className="h-4 w-4" />{open ? "Cancel" : "Add member"}</Button>}
      />

      {open && (
        <Card className="mb-4">
          <CardTitle>New team member</CardTitle>
          <CardDescription>Defaults to the vendor-user role.</CardDescription>
          <form
            className="mt-4 grid gap-3 md:grid-cols-2"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate();
            }}
          >
            <div><Label>First name</Label><Input value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} required /></div>
            <div><Label>Last name</Label><Input value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} /></div>
            <div><Label>Email</Label><Input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></div>
            <div><Label>Username</Label><Input value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} /></div>
            <div><Label>Mobile</Label><Input value={form.mobile} onChange={(e) => setForm({ ...form, mobile: e.target.value })} /></div>
            <div><Label>Password</Label><Input type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={8} /></div>
            <div className="md:col-span-2"><Button type="submit" disabled={create.isPending}>{create.isPending ? "Adding…" : "Add member"}</Button></div>
          </form>
        </Card>
      )}

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase text-zinc-500">
              <tr>
                <th className="pb-2">Name</th><th>Email</th><th>Username</th><th>Status</th><th>Joined</th><th className="text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {(data ?? []).map((m) => (
                <tr key={m.id} className="border-t border-zinc-200 dark:border-zinc-800">
                  <td className="py-2 font-medium">{[m.first_name, m.last_name].filter(Boolean).join(" ") || "—"}</td>
                  <td className="py-2 text-zinc-500">{m.email}</td>
                  <td className="py-2 text-zinc-500">{m.username || "—"}</td>
                  <td className="py-2">{m.status === 1 ? "Active" : "Inactive"}</td>
                  <td className="py-2 text-zinc-500">{new Date(m.created_at).toLocaleDateString()}</td>
                  <td className="space-x-2 py-2 text-right">
                    <Button size="sm" variant="outline" onClick={() => loginAs(m.id)}>Login as</Button>
                    <Button size="sm" variant="danger" onClick={() => remove.mutate(m.id)}>Archive</Button>
                  </td>
                </tr>
              ))}
              {!isLoading && (data?.length ?? 0) === 0 && (
                <tr><td colSpan={6} className="py-4 text-center text-zinc-400">No members yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
