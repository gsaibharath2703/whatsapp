"use client";

import { useState, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Card, CardTitle, CardDescription } from "@/components/ui/card";
import { api } from "@/lib/api";

const schema = z.object({
  email: z.string().email(),
  token: z.string().min(1),
  password: z.string().min(8),
});
type FormValues = z.infer<typeof schema>;

function ResetForm() {
  const params = useSearchParams();
  const router = useRouter();
  const [submitting, setSubmitting] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: params.get("email") ?? "", token: params.get("token") ?? "", password: "" },
  });

  async function onSubmit(values: FormValues) {
    setSubmitting(true);
    try {
      await api.post("/api/v1/auth/reset-password", values);
      toast.success("Password updated — please sign in.");
      router.replace("/login");
    } catch (e: any) {
      toast.error(e?.detail ?? "Reset failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardTitle>Reset password</CardTitle>
      <CardDescription>Enter your email, the reset token, and a new password (≥ 8 chars).</CardDescription>
      <form className="mt-6 space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" {...register("email")} />
          {errors.email && <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>}
        </div>
        <div>
          <Label htmlFor="token">Reset token</Label>
          <Input id="token" {...register("token")} />
          {errors.token && <p className="mt-1 text-xs text-rose-500">{errors.token.message}</p>}
        </div>
        <div>
          <Label htmlFor="password">New password</Label>
          <Input id="password" type="password" {...register("password")} />
          {errors.password && <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>}
        </div>
        <Button type="submit" className="w-full" disabled={submitting}>{submitting ? "Updating…" : "Update password"}</Button>
      </form>
    </Card>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="text-sm text-zinc-500">Loading…</div>}>
      <ResetForm />
    </Suspense>
  );
}
