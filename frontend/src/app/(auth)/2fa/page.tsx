"use client";

import { useState, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Card, CardTitle, CardDescription } from "@/components/ui/card";
import { api, saveTokens } from "@/lib/api";

function TwoFAForm() {
  const router = useRouter();
  const params = useSearchParams();
  const ticket = params.get("ticket") ?? "";
  const [code, setCode] = useState("");
  const [recovery, setRecovery] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function submit(useRecovery = false) {
    if (!ticket) {
      toast.error("Missing 2FA ticket — please log in again.");
      return;
    }
    setSubmitting(true);
    try {
      const data = await api.post<{ access_token: string; refresh_token: string }>(
        useRecovery ? "/api/v1/auth/2fa/recovery" : "/api/v1/auth/2fa/challenge",
        { ticket, code: useRecovery ? recovery : code },
      );
      saveTokens(data.access_token, data.refresh_token);
      const me = await api.get<{ role_slug: string }>("/api/v1/auth/me");
      router.push(me.role_slug === "super-admin" ? "/admin" : "/console");
    } catch (e: any) {
      toast.error(e?.detail ?? "Invalid code");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardTitle>Two-factor authentication</CardTitle>
      <CardDescription>Enter the 6-digit code from your authenticator app.</CardDescription>
      <div className="mt-6 space-y-4">
        <div>
          <Label htmlFor="code">Code</Label>
          <Input id="code" value={code} onChange={(e) => setCode(e.target.value)} placeholder="123456" autoComplete="one-time-code" />
        </div>
        <Button className="w-full" onClick={() => submit(false)} disabled={submitting}>Verify</Button>
        <div className="rounded-lg border border-dashed border-zinc-300 p-3 dark:border-zinc-700">
          <Label htmlFor="recovery">Use recovery code</Label>
          <Input id="recovery" value={recovery} onChange={(e) => setRecovery(e.target.value)} placeholder="aaaa-bbbb-cccc" />
          <Button variant="outline" className="mt-3 w-full" onClick={() => submit(true)} disabled={submitting}>Use recovery</Button>
        </div>
      </div>
    </Card>
  );
}

export default function TwoFAPage() {
  return (
    <Suspense fallback={<div className="text-sm text-zinc-500">Loading…</div>}>
      <TwoFAForm />
    </Suspense>
  );
}
