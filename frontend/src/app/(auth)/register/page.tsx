"use client";

import { useState } from "react";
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
  vendor_name: z.string().min(2),
  first_name: z.string().min(1),
  last_name: z.string().optional(),
  username: z.string().min(3),
  email: z.string().email(),
  mobile: z.string().optional(),
  password: z.string().min(8),
  accept_terms: z.boolean().refine((v) => v, { message: "Please accept the terms" }),
});

type FormValues = z.infer<typeof schema>;

export default function RegisterPage() {
  const router = useRouter();
  const [submitting, setSubmitting] = useState(false);
  const { register, handleSubmit, formState: { errors } } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { accept_terms: true },
  });

  async function onSubmit(values: FormValues) {
    setSubmitting(true);
    try {
      const data = await api.post<{ access_token: string; refresh_token: string }>(
        "/api/v1/auth/register",
        values,
      );
      saveTokens(data.access_token, data.refresh_token);
      toast.success("Account created");
      router.push("/console");
    } catch (e: any) {
      toast.error(e?.detail ?? "Registration failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardTitle>Register as Vendor</CardTitle>
      <CardDescription>Create your IonoraConnect workspace.</CardDescription>
      <form className="mt-6 space-y-3" onSubmit={handleSubmit(onSubmit)}>
        <div>
          <Label>Vendor / Company name</Label>
          <Input {...register("vendor_name")} />
          {errors.vendor_name && <p className="mt-1 text-xs text-rose-500">{errors.vendor_name.message}</p>}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <Label>First name</Label>
            <Input {...register("first_name")} />
          </div>
          <div>
            <Label>Last name</Label>
            <Input {...register("last_name")} />
          </div>
        </div>
        <div>
          <Label>Username</Label>
          <Input {...register("username")} />
          {errors.username && <p className="mt-1 text-xs text-rose-500">{errors.username.message}</p>}
        </div>
        <div>
          <Label>Email</Label>
          <Input type="email" {...register("email")} />
          {errors.email && <p className="mt-1 text-xs text-rose-500">{errors.email.message}</p>}
        </div>
        <div>
          <Label>Mobile (optional)</Label>
          <Input {...register("mobile")} />
        </div>
        <div>
          <Label>Password</Label>
          <Input type="password" {...register("password")} />
          {errors.password && <p className="mt-1 text-xs text-rose-500">{errors.password.message}</p>}
        </div>
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" {...register("accept_terms")} className="rounded" />
          I accept the terms and privacy policy
        </label>
        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Creating..." : "Create account"}
        </Button>
      </form>
      <div className="mt-4 text-center text-sm text-zinc-500">
        Already have an account? <Link href="/login" className="text-brand-600 hover:underline">Sign in</Link>
      </div>
    </Card>
  );
}
