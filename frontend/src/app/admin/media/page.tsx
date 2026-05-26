"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Upload, Trash2 } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

type Item = { name: string; kind: string; url: string; size: number };

const KINDS = ["logo", "logo_dark", "logo_small", "favicon", "favicon_dark"] as const;

export default function AdminMediaPage() {
  const qc = useQueryClient();
  const list = useQuery({ queryKey: ["admin-media"], queryFn: () => api.get<Item[]>("/api/v1/media/admin") });

  const upload = useMutation({
    mutationFn: ({ kind, file }: { kind: string; file: File }) => {
      const fd = new FormData();
      fd.set("file", file);
      return api.upload(`/api/v1/media/admin/${kind}`, fd);
    },
    onSuccess: () => {
      toast.success("Uploaded");
      qc.invalidateQueries({ queryKey: ["admin-media"] });
    },
  });

  const remove = useMutation({
    mutationFn: ({ kind, name }: { kind: string; name: string }) => api.delete(`/api/v1/media/admin/${kind}/${encodeURIComponent(name)}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-media"] }),
  });

  return (
    <>
      <PageHeader title="Media Library" description="Logo, favicon, dark theme variants and other admin assets." />
      <Card className="mb-4">
        <CardTitle>Upload</CardTitle>
        <CardDescription>Upload site logos, favicons, and dark theme variants.</CardDescription>
        <div className="mt-4 flex flex-wrap gap-3">
          {KINDS.map((kind) => (
            <label key={kind} className="cursor-pointer rounded-lg border border-dashed border-zinc-300 p-4 text-sm dark:border-zinc-700">
              <span className="flex items-center gap-2"><Upload className="h-4 w-4" />{kind.replace("_", " ")}</span>
              <input
                type="file"
                className="hidden"
                accept="image/*"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) upload.mutate({ kind, file: f });
                }}
              />
            </label>
          ))}
        </div>
      </Card>
      <Card>
        <CardTitle>Library</CardTitle>
        <div className="mt-4 grid gap-3 md:grid-cols-3 xl:grid-cols-4">
          {list.data?.map((it) => (
            <div key={`${it.kind}/${it.name}`} className="rounded-lg border border-zinc-200 p-3 text-sm dark:border-zinc-800">
              <div className="mb-2 flex h-32 items-center justify-center overflow-hidden rounded bg-zinc-100 dark:bg-zinc-800">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={`${process.env.NEXT_PUBLIC_API_URL}${it.url}`} alt={it.name} className="max-h-full max-w-full" />
              </div>
              <div className="flex items-center justify-between">
                <div>
                  <div className="font-medium text-xs">{it.kind}</div>
                  <div className="text-[10px] text-zinc-500">{(it.size / 1024).toFixed(1)} KB</div>
                </div>
                <Button size="sm" variant="danger" onClick={() => remove.mutate({ kind: it.kind, name: it.name })}><Trash2 className="h-4 w-4" /></Button>
              </div>
            </div>
          ))}
          {!list.data?.length && <div className="col-span-full text-sm text-zinc-500">Upload assets above to populate this library.</div>}
        </div>
      </Card>
    </>
  );
}
