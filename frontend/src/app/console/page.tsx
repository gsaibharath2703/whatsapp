"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardTitle } from "@/components/ui/card";

type Stats = {
  contacts_count: number;
  campaigns_count: number;
  templates_count: number;
  unread_messages_count: number;
  sent_today: number;
  queue_pending: number;
};

export default function VendorDashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ["vendor-stats"],
    queryFn: () => api.get<Stats>("/api/v1/dashboard/vendor"),
  });

  const tiles = [
    { label: "Contacts", value: data?.contacts_count },
    { label: "Campaigns", value: data?.campaigns_count },
    { label: "Templates", value: data?.templates_count },
    { label: "Unread Messages", value: data?.unread_messages_count },
    { label: "Sent Today", value: data?.sent_today },
    { label: "Queue Pending", value: data?.queue_pending },
  ];

  return (
    <>
      <PageHeader title="Vendor Dashboard" description="Your workspace at a glance." />
      <div className="grid gap-4 md:grid-cols-3">
        {tiles.map((t) => (
          <Card key={t.label}>
            <CardTitle className="text-sm font-medium text-zinc-500">{t.label}</CardTitle>
            <div className="mt-2 text-3xl font-bold">{isLoading ? "…" : t.value ?? 0}</div>
          </Card>
        ))}
      </div>

      <div className="mt-6">
        <Card>
          <CardTitle>Quick start</CardTitle>
          <ol className="mt-4 space-y-2 text-sm text-zinc-600 dark:text-zinc-300">
            <li>1. Configure WhatsApp Cloud API credentials in <strong>Settings → WhatsApp Cloud API</strong> (Phase B).</li>
            <li>2. Sync templates from Meta.</li>
            <li>3. Import contacts (CSV/XLSX) or create them manually.</li>
            <li>4. Launch your first campaign.</li>
          </ol>
        </Card>
      </div>
    </>
  );
}
