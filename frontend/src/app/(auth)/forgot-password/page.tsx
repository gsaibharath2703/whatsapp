"use client";

import { useState } from "react";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Card, CardTitle, CardDescription } from "@/components/ui/card";
import { api } from "@/lib/api";

const schema = z.object({ email: z.string().email() });
type FormValues = z.infer<typeof schema>;

export default function ForgotPasswordPage() {
  const [submitting, setSubmitting] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm<FormValues>({ resolver: zodResolver(schema) });

  async function onSubmit(values: FormValues) {
    setSubmitting(true);
    try {
      await api.post("/api/v1/auth/forgot-password", values);
      toast.success("If that email exists, a reset link has been sent.");
    } catch (e: any) {
      toast.error(e?.detail ?? "Request failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardTitle>Forgot password</CardTitle>
      <CardDescription>Enter your account email and we&apos;ll send a reset link.</CardDescription>
      <form className="mt-6 space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label htmlFor="email">Email</Label>
          <Input id="email" type="email" autoComplete="email" {...register("email")} />
          {errors.email && <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>}
        </div>
        <Button type="submit" className="w-full" disabled={submitting}>{submitting ? "Sending…" : "Send reset link"}</Button>
      </form>
      <div className="mt-4 text-center text-sm">
        <Link href="/login" className="text-brand-600 hover:underline">Back to sign in</Link>
      </div>
    </Card>
  );
}
