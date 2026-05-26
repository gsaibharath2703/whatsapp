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

type Vendor = {
  id: string;
  name: string;
  slug: string;
  status: number;
  created_at: string;
};

const initialForm = {
  name: "",
  admin_first_name: "",
  admin_last_name: "",
  admin_username: "",
  admin_email: "",
  admin_password: "",
  admin_mobile: "",
};

export default function VendorsPage() {
  const qc = useQueryClient();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(initialForm);
  const { data, isLoading } = useQuery({
    queryKey: ["vendors"],
    queryFn: () => api.get<Vendor[]>("/api/v1/vendors"),
  });

  const create = useMutation({
    mutationFn: () => api.post<Vendor>("/api/v1/vendors", form),
    onSuccess: () => {
      toast.success("Vendor created");
      setForm(initialForm);
      setOpen(false);
      qc.invalidateQueries({ queryKey: ["vendors"] });
    },
    onError: (e: any) => toast.error(e?.detail ?? "Could not create"),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/api/v1/vendors/${id}`),
    onSuccess: () => {
      toast.success("Vendor archived");
      qc.invalidateQueries({ queryKey: ["vendors"] });
    },
  });

  async function loginAs(vendorId: string) {
    try {
      const data = await api.post<{ access_token: string; refresh_token: string }>(`/api/v1/vendors/${vendorId}/login-as`);
      saveTokens(data.access_token, data.refresh_token);
      toast.success("Impersonating vendor admin");
      router.push("/console");
    } catch (e: any) {
      toast.error(e?.detail ?? "Could not impersonate");
    }
  }

  return (
    <>
      <PageHeader
        title="Vendors"
        description="Manage tenant vendors and impersonate vendor admins."
        actions={<Button onClick={() => setOpen((v) => !v)}><Plus className="h-4 w-4" />{open ? "Cancel" : "Add Vendor"}</Button>}
      />

      {open && (
        <Card className="mb-4">
          <CardTitle>New vendor</CardTitle>
          <CardDescription>Creates a tenant and seeds an admin user.</CardDescription>
          <form
            className="mt-5 grid gap-3 md:grid-cols-2"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate();
            }}
          >
            <div><Label>Vendor name</Label><Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></div>
            <div><Label>Admin email</Label><Input type="email" value={form.admin_email} onChange={(e) => setForm({ ...form, admin_email: e.target.value })} required /></div>
            <div><Label>Admin first name</Label><Input value={form.admin_first_name} onChange={(e) => setForm({ ...form, admin_first_name: e.target.value })} required /></div>
            <div><Label>Admin last name</Label><Input value={form.admin_last_name} onChange={(e) => setForm({ ...form, admin_last_name: e.target.value })} /></div>
            <div><Label>Username</Label><Input value={form.admin_username} onChange={(e) => setForm({ ...form, admin_username: e.target.value })} required /></div>
            <div><Label>Mobile</Label><Input value={form.admin_mobile} onChange={(e) => setForm({ ...form, admin_mobile: e.target.value })} /></div>
            <div className="md:col-span-2"><Label>Password (≥ 8 chars)</Label><Input type="password" value={form.admin_password} onChange={(e) => setForm({ ...form, admin_password: e.target.value })} required minLength={8} /></div>
            <div className="md:col-span-2">
              <Button type="submit" disabled={create.isPending}>{create.isPending ? "Creating…" : "Create vendor"}</Button>
            </div>
          </form>
        </Card>
      )}

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase text-zinc-500">
              <tr>
                <th className="pb-2">Name</th>
                <th className="pb-2">Slug</th>
                <th className="pb-2">Status</th>
                <th className="pb-2">Registered</th>
                <th className="pb-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody>
              {(data ?? []).map((v) => (
                <tr key={v.id} className="border-t border-zinc-200 dark:border-zinc-800">
                  <td className="py-2 font-medium">{v.name}</td>
                  <td className="py-2 text-zinc-500">{v.slug}</td>
                  <td className="py-2">{v.status === 1 ? "Active" : v.status === 5 ? "Deleted" : v.status}</td>
                  <td className="py-2 text-zinc-500">{new Date(v.created_at).toLocaleString()}</td>
                  <td className="space-x-2 py-2 text-right">
                    <Button size="sm" variant="outline" onClick={() => loginAs(v.id)}>Login as</Button>
                    <Button size="sm" variant="danger" onClick={() => remove.mutate(v.id)}>Archive</Button>
                  </td>
                </tr>
              ))}
              {!isLoading && (data?.length ?? 0) === 0 && (
                <tr><td colSpan={5} className="py-4 text-center text-zinc-400">No vendors yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
