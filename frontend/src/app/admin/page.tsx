"use client";

import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardTitle } from "@/components/ui/card";

type Stats = {
  total_vendors: number;
  active_vendors: number;
  recent_vendors: { id: string; name: string; status: number; created_at: string }[];
};

export default function AdminDashboardPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["central-stats"],
    queryFn: () => api.get<Stats>("/api/v1/dashboard/central"),
  });

  return (
    <>
      <PageHeader title="Central Dashboard" description="Vendor onboarding, subscriptions, and platform health." />

      <div className="grid gap-4 md:grid-cols-3">
        <Card>
          <CardTitle>Total Vendors</CardTitle>
          <div className="mt-2 text-3xl font-bold">{isLoading ? "…" : data?.total_vendors ?? 0}</div>
        </Card>
        <Card>
          <CardTitle>Active Vendors</CardTitle>
          <div className="mt-2 text-3xl font-bold">{isLoading ? "…" : data?.active_vendors ?? 0}</div>
        </Card>
        <Card>
          <CardTitle>Build</CardTitle>
          <div className="mt-2 text-sm text-zinc-500">Phase A · skeleton</div>
        </Card>
      </div>

      <div className="mt-6">
        <Card>
          <CardTitle>Recent Vendors</CardTitle>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="text-left text-xs uppercase text-zinc-500">
                <tr>
                  <th className="pb-2">Vendor</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2">Registered</th>
                </tr>
              </thead>
              <tbody>
                {(data?.recent_vendors ?? []).map((v) => (
                  <tr key={v.id} className="border-t border-zinc-200 dark:border-zinc-800">
                    <td className="py-2">{v.name}</td>
                    <td className="py-2">{v.status === 1 ? "Active" : v.status === 5 ? "Deleted" : v.status}</td>
                    <td className="py-2 text-zinc-500">{new Date(v.created_at).toLocaleString()}</td>
                  </tr>
                ))}
                {!isLoading && (data?.recent_vendors?.length ?? 0) === 0 && (
                  <tr><td colSpan={3} className="py-4 text-center text-zinc-400">No vendors yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
