"use client";

import { useState } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";

export default function ContactPage() {
  const [form, setForm] = useState({ name: "", email: "", subject: "", message: "" });
  const [submitting, setSubmitting] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.post("/api/v1/home/contact", form);
      toast.success("Message sent — we&apos;ll be in touch.");
      setForm({ name: "", email: "", subject: "", message: "" });
    } catch (err: any) {
      toast.error(err?.detail ?? "Could not submit");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="surface min-h-screen">
      <header className="container mx-auto flex items-center justify-between px-6 py-6">
        <Link href="/" className="text-xl font-semibold tracking-tight text-brand-600">IonoraConnect</Link>
        <nav className="flex items-center gap-2">
          <Link href="/login"><Button variant="ghost" size="sm">Login</Button></Link>
          <Link href="/register"><Button size="sm">Get Started</Button></Link>
        </nav>
      </header>
      <section className="container mx-auto max-w-xl px-6 py-12">
        <Card>
          <CardTitle>Contact us</CardTitle>
          <CardDescription>Questions or feedback? Send us a note.</CardDescription>
          <form className="mt-6 space-y-4" onSubmit={submit}>
            <div>
              <Label htmlFor="name">Name</Label>
              <Input id="name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="subject">Subject</Label>
              <Input id="subject" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} />
            </div>
            <div>
              <Label htmlFor="message">Message</Label>
              <textarea id="message" required rows={5} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })}
                className="w-full rounded-lg border border-zinc-300 bg-white p-3 text-sm outline-none focus:border-brand-500 dark:border-zinc-700 dark:bg-zinc-900" />
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>{submitting ? "Sending…" : "Send message"}</Button>
          </form>
        </Card>
      </section>
    </main>
  );
}
