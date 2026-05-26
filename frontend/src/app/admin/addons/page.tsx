"use client";

import { useQuery } from "@tanstack/react-query";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

export default function AdminAddonsPage() {
  const { data } = useQuery({
    queryKey: ["admin-addons"],
    queryFn: () => api.get<{ installed: unknown[]; available: unknown[]; message: string }>("/api/v1/admin/addons"),
  });
  return (
    <>
      <PageHeader title="Addons" description="Optional addon packages." />
      <Card>
        <CardTitle>Status</CardTitle>
        <CardDescription>{data?.message ?? "Loading…"}</CardDescription>
        <p className="mt-4 text-sm text-zinc-500">
          The legacy Laravel project loaded PHP addon zips at runtime. The Python port intentionally drops dynamic
          PHP loading; first-class equivalents (e.g. white-label, mobile-app, marketplace) ship as core modules instead.
        </p>
      </Card>
    </>
  );
}
