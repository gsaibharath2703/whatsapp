"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Copy, KeyRound, Phone, RefreshCw, Send, ShieldCheck, Webhook, XCircle } from "lucide-react";
import { toast } from "sonner";
import { api, apiBaseUrl } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";

type Status = {
  configured: boolean;
  can_send_messages: boolean;
  can_manage_templates: boolean;
  missing: string[];
  phone_number_id?: string | null;
  business_account_id?: string | null;
  webhook_verify_token?: string | null;
  webhook_url?: string | null;
};

type BusinessProfile = {
  configured: boolean;
  response?: {
    data?: Array<{
      about?: string;
      address?: string;
      description?: string;
      email?: string;
      profile_picture_url?: string;
      vertical?: string;
      websites?: string[];
    }>;
  };
};

type DisplayName = {
  configured: boolean;
  response?: {
    verified_name?: string;
    display_phone_number?: string;
    quality_rating?: string;
    name_status?: string;
    code_verification_status?: string;
  };
};

export function CloudApiOperations() {
  const qc = useQueryClient();
  const status = useQuery({
    queryKey: ["whatsapp-status"],
    queryFn: () => api.get<Status>("/api/v1/whatsapp/status"),
  });

  return (
    <div className="space-y-4">
      <StatusCard status={status.data} loading={status.isLoading} />
      <WebhookCard status={status.data} />
      <SendTestCard disabled={!status.data?.can_send_messages} />
      <BusinessProfileCard />
      <DisplayNameCard />
      <RegisterPhoneCard disabled={!status.data?.can_send_messages} />
      <TemplateAnalyticsCard onChanged={() => qc.invalidateQueries({ queryKey: ["whatsapp-status"] })} />
      <DangerZone />
    </div>
  );
}

// ---------- Status ----------

function StatusCard({ status, loading }: { status?: Status; loading: boolean }) {
  if (loading) return <Card>Loading status…</Card>;
  if (!status) return null;
  const Ok = ({ ok, label }: { ok: boolean; label: string }) => (
    <span className="inline-flex items-center gap-1.5 rounded-md bg-zinc-100 px-2 py-1 text-xs dark:bg-zinc-800">
      {ok ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> : <XCircle className="h-3.5 w-3.5 text-rose-600" />}
      {label}
    </span>
  );
  return (
    <Card>
      <CardTitle className="mb-2 flex items-center gap-2">
        <CheckCircle2 className="h-4 w-4" />Connection status
      </CardTitle>
      <div className="flex flex-wrap gap-2">
        <Ok ok={status.can_send_messages} label="Can send messages" />
        <Ok ok={status.can_manage_templates} label="Can manage templates" />
        <Ok ok={status.configured} label="Credentials present" />
      </div>
      {status.missing?.length ? (
        <div className="mt-3 text-xs text-rose-600">Missing: {status.missing.join(", ")}</div>
      ) : null}
      <div className="mt-3 grid gap-2 text-xs text-zinc-500">
        {status.phone_number_id && <div>Phone Number ID: <code>{status.phone_number_id}</code></div>}
        {status.business_account_id && <div>Business Account ID: <code>{status.business_account_id}</code></div>}
      </div>
    </Card>
  );
}

// ---------- Webhook ----------

function WebhookCard({ status }: { status?: Status }) {
  const [vendorId, setVendorId] = useState<string>("");
  useEffect(() => {
    try {
      const raw = typeof window !== "undefined" ? localStorage.getItem("user_payload") : null;
      if (raw) setVendorId(JSON.parse(raw)?.vendor_id || "");
    } catch {
      /* ignore */
    }
  }, []);

  const webhookUrl =
    status?.webhook_url ??
    (vendorId ? `${apiBaseUrl()}/api/v1/whatsapp/webhook/${vendorId}` : "");
  const verifyToken = status?.webhook_verify_token ?? "";

  function copy(value: string, label: string) {
    if (!value) return;
    navigator.clipboard.writeText(value);
    toast.success(`${label} copied`);
  }

  return (
    <Card>
      <CardTitle className="mb-2 flex items-center gap-2">
        <Webhook className="h-4 w-4" />Webhook
      </CardTitle>
      <CardDescription className="mb-4">
        Paste these into Meta → WABA → Configuration → Webhook. Then subscribe to <code>messages</code>, <code>message_template_status_update</code>, <code>account_review_update</code>.
      </CardDescription>
      <div className="space-y-3">
        <div>
          <Label>Callback URL</Label>
          <div className="mt-1 flex gap-2">
            <Input readOnly value={webhookUrl} />
            <Button variant="outline" onClick={() => copy(webhookUrl, "Callback URL")}>
              <Copy className="h-4 w-4" />
            </Button>
          </div>
        </div>
        <div>
          <Label>Verify token</Label>
          <div className="mt-1 flex gap-2">
            <Input readOnly value={verifyToken} />
            <Button variant="outline" onClick={() => copy(verifyToken, "Verify token")}>
              <Copy className="h-4 w-4" />
            </Button>
          </div>
        </div>
      </div>
    </Card>
  );
}

// ---------- Send Test ----------

function SendTestCard({ disabled }: { disabled: boolean }) {
  const [to, setTo] = useState("");
  const [body, setBody] = useState("Hello from IonoraConnect!");
  const send = useMutation({
    mutationFn: () => api.post<{ configured: boolean; sent: boolean; status_code: number; response?: unknown }>("/api/v1/whatsapp/send-test", { to, body }),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else if (r.sent) toast.success("Test message sent");
      else toast.error(`Meta rejected: HTTP ${r.status_code}`);
    },
    onError: (e: any) => toast.error(e?.detail ?? "Failed"),
  });
  return (
    <Card>
      <CardTitle className="mb-2 flex items-center gap-2">
        <Send className="h-4 w-4" />Send test message
      </CardTitle>
      <CardDescription className="mb-4">
        Test that your credentials send a message end-to-end. Recipient must have messaged you in the last 24h or be inside a template.
      </CardDescription>
      <div className="grid gap-3 sm:grid-cols-[1fr_2fr_auto] sm:items-end">
        <div>
          <Label>To (with country code)</Label>
          <Input value={to} onChange={(e) => setTo(e.target.value)} placeholder="+919999999999" />
        </div>
        <div>
          <Label>Body</Label>
          <Input value={body} onChange={(e) => setBody(e.target.value)} />
        </div>
        <Button disabled={disabled || !to || !body || send.isPending} onClick={() => send.mutate()}>
          Send test
        </Button>
      </div>
    </Card>
  );
}

// ---------- Business Profile ----------

function BusinessProfileCard() {
  const profile = useQuery({
    queryKey: ["whatsapp-business-profile"],
    queryFn: () => api.get<BusinessProfile>("/api/v1/whatsapp/business-profile"),
  });
  const [form, setForm] = useState({
    about: "",
    address: "",
    description: "",
    email: "",
    vertical: "",
    websites: "",
  });
  useEffect(() => {
    const p = profile.data?.response?.data?.[0];
    if (p) {
      setForm({
        about: p.about ?? "",
        address: p.address ?? "",
        description: p.description ?? "",
        email: p.email ?? "",
        vertical: p.vertical ?? "",
        websites: (p.websites || []).join(", "),
      });
    }
  }, [profile.data]);
  const save = useMutation({
    mutationFn: () =>
      api.put<{ configured: boolean; success: boolean }>("/api/v1/whatsapp/business-profile", {
        about: form.about,
        address: form.address,
        description: form.description,
        email: form.email,
        vertical: form.vertical,
        websites: form.websites
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      }),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else if (r.success) toast.success("Profile updated on Meta");
      else toast.error("Meta rejected the update");
    },
  });
  const verticals = [
    "AUTO",
    "BEAUTY",
    "APPAREL",
    "EDU",
    "ENTERTAIN",
    "EVENT_PLAN",
    "FINANCE",
    "GROCERY",
    "GOVT",
    "HOTEL",
    "HEALTH",
    "NONPROFIT",
    "PROF_SERVICES",
    "RETAIL",
    "TRAVEL",
    "RESTAURANT",
    "OTHER",
  ];
  return (
    <Card>
      <CardTitle className="mb-2">Business profile</CardTitle>
      <CardDescription className="mb-4">Shown to customers in their WhatsApp business profile.</CardDescription>
      <div className="grid gap-3 sm:grid-cols-2">
        <div>
          <Label>About</Label>
          <Input value={form.about} onChange={(e) => setForm({ ...form, about: e.target.value })} maxLength={139} />
        </div>
        <div>
          <Label>Email</Label>
          <Input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </div>
        <div>
          <Label>Address</Label>
          <Input value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} maxLength={256} />
        </div>
        <div>
          <Label>Vertical</Label>
          <select
            className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
            value={form.vertical}
            onChange={(e) => setForm({ ...form, vertical: e.target.value })}
          >
            <option value="">—</option>
            {verticals.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </div>
        <div className="sm:col-span-2">
          <Label>Description</Label>
          <Input value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} maxLength={256} />
        </div>
        <div className="sm:col-span-2">
          <Label>Websites (comma-separated, max 2)</Label>
          <Input value={form.websites} onChange={(e) => setForm({ ...form, websites: e.target.value })} />
        </div>
      </div>
      <div className="mt-4">
        <Button disabled={save.isPending} onClick={() => save.mutate()}>
          Save business profile
        </Button>
      </div>
    </Card>
  );
}

// ---------- Display Name ----------

function DisplayNameCard() {
  const display = useQuery({
    queryKey: ["whatsapp-display-name"],
    queryFn: () => api.get<DisplayName>("/api/v1/whatsapp/display-name"),
  });
  const [name, setName] = useState("");
  const change = useMutation({
    mutationFn: () => api.put<{ configured: boolean; success: boolean }>("/api/v1/whatsapp/display-name", { new_name: name }),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else if (r.success) toast.success("Name change requested — Meta will review");
      else toast.error("Meta rejected the name change");
    },
  });
  const r = display.data?.response;
  return (
    <Card>
      <CardTitle className="mb-2">Display name</CardTitle>
      <CardDescription className="mb-4">
        Verified name shown next to your phone in chats. Changes are reviewed by Meta.
      </CardDescription>
      <div className="grid gap-3 sm:grid-cols-2 sm:items-end">
        <div className="space-y-1 text-sm">
          {r?.verified_name && (
            <div>
              Verified: <strong>{r.verified_name}</strong>
            </div>
          )}
          {r?.display_phone_number && <div>Number: {r.display_phone_number}</div>}
          {r?.quality_rating && <div>Quality: {r.quality_rating}</div>}
          {r?.name_status && <div>Name status: {r.name_status}</div>}
        </div>
        <div className="flex gap-2">
          <Input placeholder="New display name" value={name} onChange={(e) => setName(e.target.value)} />
          <Button onClick={() => change.mutate()} disabled={!name || change.isPending}>
            Request change
          </Button>
        </div>
      </div>
    </Card>
  );
}

// ---------- Register Phone ----------

function RegisterPhoneCard({ disabled }: { disabled: boolean }) {
  const [pin, setPin] = useState("");
  const [twoStepPin, setTwoStepPin] = useState("");
  const register = useMutation({
    mutationFn: () => api.post<{ configured: boolean; success: boolean }>("/api/v1/whatsapp/register-phone-number", { pin }),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else if (r.success) toast.success("Phone registered");
      else toast.error("Meta rejected registration");
    },
  });
  const twoStep = useMutation({
    mutationFn: () => api.post<{ configured: boolean; success: boolean }>("/api/v1/whatsapp/two-step-verification", { pin: twoStepPin }),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else if (r.success) toast.success("Two-step PIN updated");
      else toast.error("Meta rejected the PIN");
    },
  });
  return (
    <Card>
      <CardTitle className="mb-2 flex items-center gap-2">
        <KeyRound className="h-4 w-4" />Phone & PIN
      </CardTitle>
      <CardDescription className="mb-4">
        Register the phone number with Meta and (optionally) set a 6-digit two-step verification PIN.
      </CardDescription>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <Label>Register phone with this PIN</Label>
            <Input
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/[^0-9]/g, "").slice(0, 6))}
              placeholder="6-digit PIN"
              inputMode="numeric"
            />
          </div>
          <Button disabled={disabled || pin.length < 6 || register.isPending} onClick={() => register.mutate()}>
            <Phone className="h-4 w-4" />Register
          </Button>
        </div>
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <Label>Two-step verification PIN</Label>
            <Input
              value={twoStepPin}
              onChange={(e) => setTwoStepPin(e.target.value.replace(/[^0-9]/g, "").slice(0, 6))}
              placeholder="6-digit PIN"
              inputMode="numeric"
            />
          </div>
          <Button disabled={disabled || twoStepPin.length < 6 || twoStep.isPending} onClick={() => twoStep.mutate()}>
            <ShieldCheck className="h-4 w-4" />Set PIN
          </Button>
        </div>
      </div>
    </Card>
  );
}

// ---------- Template Analytics ----------

function TemplateAnalyticsCard({ onChanged }: { onChanged: () => void }) {
  const enable = useMutation({
    mutationFn: () => api.post<{ configured: boolean; success: boolean }>("/api/v1/whatsapp/enable-template-analytics"),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else if (r.success) {
        toast.success("Template analytics enabled");
        onChanged();
      } else toast.error("Meta rejected the change");
    },
  });
  return (
    <Card>
      <CardTitle className="mb-2">Template analytics</CardTitle>
      <CardDescription className="mb-4">
        Enables per-template send/delivered/read/clicked metrics from Meta. Required once per WABA.
      </CardDescription>
      <Button onClick={() => enable.mutate()} disabled={enable.isPending}>
        <RefreshCw className="h-4 w-4" />Enable template analytics
      </Button>
    </Card>
  );
}

// ---------- Danger Zone ----------

function DangerZone() {
  const qc = useQueryClient();
  const sync = useMutation({
    mutationFn: () => api.post<{ configured: boolean; response?: unknown }>("/api/v1/whatsapp/sync-phone-numbers"),
    onSuccess: (r) => {
      if (r.configured === false) toast.error("Connect Cloud API first");
      else toast.success("Phone numbers synced");
    },
  });
  const disconnect = useMutation({
    mutationFn: () => api.post<{ disconnected: boolean }>("/api/v1/whatsapp/disconnect-account"),
    onSuccess: () => {
      toast.success("Account disconnected");
      qc.invalidateQueries({ queryKey: ["whatsapp-status"] });
      qc.invalidateQueries({ queryKey: ["vendor-settings"] });
    },
  });
  return (
    <Card>
      <CardTitle className="mb-2 text-rose-600">Danger zone</CardTitle>
      <CardDescription className="mb-4">
        Use these only when you know what they do. Disconnecting clears all stored Cloud API credentials for this vendor.
      </CardDescription>
      <div className="flex flex-wrap gap-2">
        <Button variant="outline" onClick={() => sync.mutate()} disabled={sync.isPending}>
          <RefreshCw className="h-4 w-4" />Sync phone numbers
        </Button>
        <Button
          variant="danger"
          onClick={() => {
            if (!confirm("Disconnect WhatsApp Cloud API for this vendor? You'll need to enter credentials again.")) return;
            disconnect.mutate();
          }}
          disabled={disconnect.isPending}
        >
          Disconnect Cloud API
        </Button>
      </div>
    </Card>
  );
}
