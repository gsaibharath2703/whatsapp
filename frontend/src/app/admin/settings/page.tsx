"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { api } from "@/lib/api";

const TABS = [
  { key: "general", label: "General", fields: ["name", "description", "contact_email", "timezone"] },
  { key: "user", label: "User / Vendor", fields: ["enable_vendor_registration", "send_welcome_email", "user_terms", "vendor_terms", "privacy_policy"] },
  { key: "currency", label: "Currency", fields: ["currency", "currency_symbol"] },
  { key: "payment", label: "Stripe", fields: ["stripe_mode", "stripe_testing_secret_key", "stripe_live_secret_key", "stripe_testing_publishable_key", "stripe_live_publishable_key", "stripe_testing_webhook_secret", "stripe_live_webhook_secret"] },
  { key: "razorpay_payment", label: "Razorpay", fields: ["razorpay_mode", "razorpay_testing_publishable_key", "razorpay_testing_secret_key", "razorpay_live_publishable_key", "razorpay_live_secret_key", "razorpay_live_webhook_secret"] },
  { key: "paystack_payment", label: "Paystack", fields: ["paystack_mode", "paystack_checkout_testing_publishable_key", "paystack_checkout_testing_secret_key", "paystack_checkout_live_publishable_key", "paystack_checkout_live_secret_key"] },
  { key: "paypal_payment", label: "PayPal", fields: ["paypal_mode", "paypal_client_id", "paypal_client_secret"] },
  { key: "yoomoney_payment", label: "YooMoney", fields: ["yoomoney_shop_id", "yoomoney_secret_key"] },
  { key: "phonepe_payment", label: "PhonePe", fields: ["phonepe_mode", "phonepe_merchant_id", "phonepe_salt_key", "phonepe_salt_index"] },
  { key: "email", label: "Email", fields: ["mail_driver", "mail_from_address", "mail_from_name", "smtp_mail_host", "smtp_mail_port", "smtp_mail_username", "smtp_mail_password_or_apikey"] },
  { key: "social-login", label: "Social Login", fields: ["allow_google_login", "google_client_id", "google_client_secret", "allow_facebook_login", "facebook_client_id", "facebook_client_secret"] },
  { key: "integrations", label: "Integrations", fields: ["microsoft_translator_api_key", "microsoft_translator_region", "recaptcha_site_key", "recaptcha_secret_key"] },
  { key: "misc_settings", label: "Misc", fields: ["cron_process_messages_per_lot", "enable_automatic_message_deletion", "delete_whatsapp_message_days", "current_app_theme", "allow_to_change_theme"] },
  { key: "application_styles_and_colors", label: "Theme · light", fields: ["app_bg_color", "app_sidebar_bg_color", "app_bs_color_primary", "app_bs_color_danger", "app_bs_color_success"] },
  { key: "application_dark_theme_styles_and_colors", label: "Theme · dark", fields: ["dark_theme_app_bg_color", "dark_theme_app_sidebar_bg_color"] },
];

function isSecretField(field: string) {
  return /secret|password|key|token/.test(field);
}

export default function AdminSettingsPage() {
  const qc = useQueryClient();
  const [active, setActive] = useState(TABS[0].key);
  const [draft, setDraft] = useState<Record<string, string>>({});
  const current = TABS.find((t) => t.key === active)!;

  const { data } = useQuery({
    queryKey: ["admin-config", active],
    queryFn: () => api.get<Record<string, any>>(`/api/v1/configurations/${active}`),
  });

  const values = { ...(Object.fromEntries(Object.entries(data ?? {}).map(([k, v]) => [k, typeof v === "object" && v && "value" in v ? (v as any).value : v]))), ...draft };

  const save = useMutation({
    mutationFn: () => api.put(`/api/v1/configurations/${active}`, draft),
    onSuccess: () => {
      setDraft({});
      toast.success("Saved");
      qc.invalidateQueries({ queryKey: ["admin-config", active] });
    },
  });

  return (
    <>
      <PageHeader title="Settings" description="Central admin configuration." />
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
            <div className="mb-4 font-medium text-zinc-700 dark:text-zinc-200">{current.label}</div>
            <div className="grid gap-3 md:grid-cols-2">
              {current.fields.map((field) => (
                <label key={field} className="text-sm">
                  <Label className="mb-1 block capitalize">{field.replaceAll("_", " ")}</Label>
                  <Input
                    type={isSecretField(field) ? "password" : "text"}
                    value={values[field] ?? ""}
                    onChange={(e) => setDraft({ ...draft, [field]: e.target.value })}
                  />
                </label>
              ))}
            </div>
            <Button className="mt-5" onClick={() => save.mutate()} disabled={save.isPending || Object.keys(draft).length === 0}>Save settings</Button>
          </Card>
        </div>
      </div>
    </>
  );
}
