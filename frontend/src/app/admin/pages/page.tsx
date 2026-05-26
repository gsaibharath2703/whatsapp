"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

type CmsPage = { id: string; page_slug: string; page_title: string; page_content: string | null; status: number };

export default function AdminPagesPage() {
  const qc = useQueryClient();
  const [form, setForm] = useState({ page_slug: "", page_title: "", page_content: "", status: 1 });
  const pages = useQuery({ queryKey: ["admin-pages"], queryFn: () => api.get<CmsPage[]>("/api/v1/pages") });
  const create = useMutation({
    mutationFn: () => api.post("/api/v1/pages", form),
    onSuccess: () => {
      setForm({ page_slug: "", page_title: "", page_content: "", status: 1 });
      qc.invalidateQueries({ queryKey: ["admin-pages"] });
    },
  });
  const remove = useMutation({ mutationFn: (id: string) => api.delete(`/api/v1/pages/${id}`), onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-pages"] }) });

  return (
    <>
      <PageHeader title="Pages" description="CMS pages for landing, terms, privacy, refund, and preview content." />
      <div className="grid gap-4 xl:grid-cols-[380px_1fr]">
        <Card>
          <CardHeader><div><CardTitle>Add page</CardTitle><CardDescription>Creates a public CMS page record.</CardDescription></div></CardHeader>
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); create.mutate(); }}>
            <Input placeholder="Slug" value={form.page_slug} onChange={(e) => setForm({ ...form, page_slug: e.target.value })} />
            <Input placeholder="Title" value={form.page_title} onChange={(e) => setForm({ ...form, page_title: e.target.value })} />
            <textarea className="min-h-40 w-full rounded-lg border border-zinc-300 bg-white p-3 text-sm dark:border-zinc-700 dark:bg-zinc-900" placeholder="Content" value={form.page_content} onChange={(e) => setForm({ ...form, page_content: e.target.value })} />
            <Button type="submit"><Plus className="h-4 w-4" />Create</Button>
          </form>
        </Card>
        <Card>
          <table className="w-full text-left text-sm">
            <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800"><tr><th className="py-2">Title</th><th>Slug</th><th>Status</th><th className="text-right">Actions</th></tr></thead>
            <tbody>
              {pages.data?.map((p) => (
                <tr key={p.id} className="border-b border-zinc-100 dark:border-zinc-800">
                  <td className="py-3 font-medium">{p.page_title}</td><td>{p.page_slug}</td><td>{p.status}</td>
                  <td className="text-right"><Button size="sm" variant="danger" onClick={() => remove.mutate(p.id)}>Delete</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      </div>
    </>
  );
}
