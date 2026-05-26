"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PageHeader } from "@/components/layout/app-shell";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { api } from "@/lib/api";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { CloudApiOperations } from "@/components/whatsapp/CloudApiOperations";

const TABS = [
  { key: "general", label: "General" },
  { key: "whatsapp_cloud_api_setup", label: "WhatsApp Cloud API" },
  { key: "bot_timing_settings", label: "Bot Timing" },
  { key: "ai_bot_settings", label: "AI Bot" },
  { key: "open_ai_bot_setup", label: "OpenAI" },
  { key: "flowise_ai_bot_setup", label: "Flowise" },
  { key: "vendor_webhook", label: "Vendor Webhook" },
];

function fieldsFor(tab: string) {
  if (tab === "whatsapp_cloud_api_setup") {
    return ["access_token", "phone_number_id", "business_account_id", "webhook_verify_token", "graph_api_version"];
  }
  if (tab === "general") return ["business_name", "business_email", "business_phone", "timezone"];
  if (tab === "open_ai_bot_setup") return ["openai_api_key", "assistant_id", "model"];
  if (tab === "flowise_ai_bot_setup") return ["flowise_url", "flowise_chatflow_id", "flowise_api_key"];
  return ["enabled", "start_time", "end_time", "failure_message"];
}

export default function VendorSettingsPage() {
  const [active, setActive] = useState("general");
  const [draft, setDraft] = useState<Record<string, string>>({});
  const qc = useQueryClient();
  const { data } = useQuery({
    queryKey: ["vendor-settings", active],
    queryFn: () => api.get<Record<string, string>>(`/api/v1/vendor-settings/${active}`),
  });
  const values = { ...(data || {}), ...draft };
  const save = useMutation({
    mutationFn: () => api.put(`/api/v1/vendor-settings/${active}`, draft),
    onSuccess: () => {
      setDraft({});
      qc.invalidateQueries({ queryKey: ["vendor-settings", active] });
      qc.invalidateQueries({ queryKey: ["whatsapp-status"] });
    },
  });
  const status = useQuery({
    queryKey: ["whatsapp-status"],
    queryFn: () => api.get<{ can_send_messages: boolean; can_manage_templates: boolean; missing: string[] }>("/api/v1/whatsapp/status"),
    enabled: active === "whatsapp_cloud_api_setup",
  });

  return (
    <>
      <PageHeader title="Settings" description="Vendor-scoped configuration, Cloud API credentials, AI, bot timing, and webhooks." />
      <div className="flex gap-6">
        <div className="w-56 shrink-0 space-y-1">
          {TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => {
                setActive(t.key);
                setDraft({});
              }}
              className={cn(
                "w-full rounded-lg px-3 py-2 text-left text-sm transition",
                active === t.key
                  ? "bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300"
                  : "text-zinc-600 hover:bg-zinc-100 dark:text-zinc-300 dark:hover:bg-zinc-800",
              )}
            >
              {t.label}
            </button>
          ))}
        </div>
        <div className="flex-1">
          <Card>
            <div className="mb-4">
              <div className="font-medium text-zinc-700 dark:text-zinc-200">{TABS.find((t) => t.key === active)?.label}</div>
              <p className="mt-1 text-sm text-zinc-500">Saved as vendor settings using the old key/value model.</p>
            </div>
            {active === "whatsapp_cloud_api_setup" && status.data && (
              <div className="mb-4 rounded-lg border border-zinc-200 bg-zinc-50 p-3 text-sm dark:border-zinc-800 dark:bg-zinc-950">
                Cloud API: {status.data.can_send_messages ? "message sending configured" : `missing ${status.data.missing.join(", ")}`}
              </div>
            )}
            <div className="grid gap-3 md:grid-cols-2">
              {fieldsFor(active).map((field) => (
                <label key={field} className="text-sm">
                  <span className="mb-1 block capitalize text-zinc-500">{field.replaceAll("_", " ")}</span>
                  <Input
                    type={field.includes("token") || field.includes("key") ? "password" : "text"}
                    value={values[field] || ""}
                    onChange={(e) => setDraft({ ...draft, [field]: e.target.value })}
                  />
                </label>
              ))}
            </div>
            <Button className="mt-5" onClick={() => save.mutate()} disabled={save.isPending || Object.keys(draft).length === 0}>Save Settings</Button>
          </Card>
          {active === "whatsapp_cloud_api_setup" && (
            <div className="mt-4">
              <CloudApiOperations />
            </div>
          )}
        </div>
      </div>
    </>
  );
}
