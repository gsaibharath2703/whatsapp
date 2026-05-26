"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Card, CardTitle, CardDescription } from "@/components/ui/card";
import { api, saveTokens } from "@/lib/api";

const schema = z.object({
  email: z.string().min(1, "Required"),
  password: z.string().min(1, "Required"),
});

type FormValues = z.infer<typeof schema>;

type LoginResponse = {
  access_token?: string;
  refresh_token?: string;
  requires_2fa?: boolean;
  ticket?: string;
};

export default function LoginPage() {
  const router = useRouter();
  const [submitting, setSubmitting] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);
  const { register, handleSubmit, setValue, formState: { errors } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "" },
  });

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const email = params.get("email");
    const password = params.get("password");
    if (email) setValue("email", email);
    if (password) setValue("password", password);
  }, [setValue]);

  async function onSubmit(values: FormValues) {
    setSubmitting(true);
    setLoginError(null);
    try {
      const data = await api.post<LoginResponse>("/api/v1/auth/login", values);
      if (data.requires_2fa && data.ticket) {
        router.push(`/2fa?ticket=${encodeURIComponent(data.ticket)}`);
        return;
      }
      if (!data.access_token || !data.refresh_token) {
        throw { detail: "Unexpected response" };
      }
      saveTokens(data.access_token, data.refresh_token);
      const me = await api.get<{ role_slug: string; vendor_id: string | null }>("/api/v1/auth/me");
      toast.success("Welcome back");
      router.push(me.role_slug === "super-admin" ? "/admin" : "/console");
    } catch (e: any) {
      const detail = e?.detail === "network_error"
        ? "Cannot reach backend API. Start backend on http://127.0.0.1:8010 and restart frontend."
        : e?.detail ?? "Login failed";
      setLoginError(detail);
      toast.error(detail);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardTitle>Account Access</CardTitle>
      <CardDescription>Sign in with email, username, or mobile.</CardDescription>
      <form className="mt-6 space-y-4" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label htmlFor="email">Email / Username / Mobile</Label>
          <Input id="email" autoComplete="username" {...register("email")} />
          {errors.email && <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>}
        </div>
        <div>
          <Label htmlFor="password">Password</Label>
          <Input id="password" type="password" autoComplete="current-password" {...register("password")} />
          {errors.password && <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>}
        </div>
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign in"}
        </Button>
        {loginError && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
            {loginError}
          </div>
        )}
      </form>
      <div className="mt-4 flex items-center justify-between text-sm">
        <Link href="/forgot-password" className="text-zinc-500 hover:underline">Forgot password?</Link>
        <Link href="/register" className="text-brand-600 hover:underline">Create account</Link>
      </div>
      <div className="mt-4 rounded-lg bg-zinc-50 p-3 text-xs text-zinc-500 dark:bg-zinc-800 dark:text-zinc-400">
        <div className="font-medium">Local seed credentials</div>
        <div>Super Admin — <code>admin@ionora.local</code> / <code>Password123!</code></div>
        <div>Vendor Admin — <code>vendor@ionora.local</code> / <code>Password123!</code></div>
      </div>
    </Card>
  );
}
