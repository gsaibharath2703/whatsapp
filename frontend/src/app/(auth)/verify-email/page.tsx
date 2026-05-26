"use client";

import { useState, Suspense, useEffect } from "react";
import { useSearchParams } from "next/navigation";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

function VerifyEmailBody() {
  const params = useSearchParams();
  const token = params.get("token");
  const [verifying, setVerifying] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    if (token) {
      setVerifying(true);
      api.post("/api/v1/auth/verify-email", { token })
        .then(() => {
          toast.success("Email verified.");
          setDone(true);
        })
        .catch((e) => toast.error(e?.detail ?? "Verification failed"))
        .finally(() => setVerifying(false));
    }
  }, [token]);

  async function resend() {
    try {
      await api.post("/api/v1/auth/verify-email/send");
      toast.success("Verification email sent.");
    } catch (e: any) {
      toast.error(e?.detail ?? "Could not send email");
    }
  }

  return (
    <Card>
      <CardTitle>Verify email</CardTitle>
      <CardDescription>
        {token
          ? verifying
            ? "Verifying your email…"
            : done
              ? "Your email is verified. You can close this window or return to your console."
              : "We could not verify your token. Request a new verification email."
          : "Click below to send a verification email to your account address."}
      </CardDescription>
      <Button className="mt-6 w-full" variant={done ? "outline" : "primary"} onClick={resend}>Send verification email</Button>
    </Card>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="text-sm text-zinc-500">Loading…</div>}>
      <VerifyEmailBody />
    </Suspense>
  );
}
