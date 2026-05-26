"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";

type Lang = { id: string; code: string; name: string; is_default: boolean; is_active: boolean };
type Trn = { id: string; key: string; value: string | null; context: string | null };

export default function AdminTranslationsPage() {
  const qc = useQueryClient();
  const [locale, setLocale] = useState("en");
  const [draft, setDraft] = useState({ key: "", value: "" });
  const [newLang, setNewLang] = useState({ code: "", name: "" });

  const langs = useQuery({ queryKey: ["admin-langs"], queryFn: () => api.get<Lang[]>("/api/v1/admin/translations/languages") });
  const trns = useQuery({ queryKey: ["admin-trns", locale], queryFn: () => api.get<Trn[]>(`/api/v1/admin/translations?locale=${locale}`) });

  const addLang = useMutation({
    mutationFn: () => api.post("/api/v1/admin/translations/languages", { ...newLang, is_default: false, is_active: true }),
    onSuccess: () => {
      toast.success("Language added");
      setNewLang({ code: "", name: "" });
      qc.invalidateQueries({ queryKey: ["admin-langs"] });
    },
  });

  const save = useMutation({
    mutationFn: () =>
      api.put("/api/v1/admin/translations", {
        locale,
        translation_key: draft.key,
        translated_value: draft.value,
      }),
    onSuccess: () => {
      toast.success("Saved");
      setDraft({ key: "", value: "" });
      qc.invalidateQueries({ queryKey: ["admin-trns", locale] });
    },
  });

  const autoTranslate = useMutation({
    mutationFn: (text: string) => api.post<{ configured: boolean; response?: any; message?: string }>("/api/v1/admin/translations/auto-translate", { text, to: locale }),
    onSuccess: (data) => {
      if (!data.configured) {
        toast.error(data.message ?? "Microsoft Translator not configured");
        return;
      }
      const translated = data.response?.[0]?.translations?.[0]?.text;
      if (translated) setDraft((d) => ({ ...d, value: translated }));
    },
  });

  return (
    <>
      <PageHeader title="Translations" description="Languages, translation key/value pairs, and Microsoft auto-translate." />
      <div className="grid gap-4 xl:grid-cols-[320px_1fr]">
        <Card>
          <CardTitle>Languages</CardTitle>
          <CardDescription>Add and select languages.</CardDescription>
          <form
            className="mt-4 grid gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              addLang.mutate();
            }}
          >
            <div><Label>Code (e.g. fr)</Label><Input value={newLang.code} onChange={(e) => setNewLang({ ...newLang, code: e.target.value })} required maxLength={10} /></div>
            <div><Label>Name</Label><Input value={newLang.name} onChange={(e) => setNewLang({ ...newLang, name: e.target.value })} required /></div>
            <Button type="submit" size="sm" disabled={addLang.isPending}>Add language</Button>
          </form>
          <div className="mt-5 space-y-1">
            {langs.data?.map((l) => (
              <button key={l.id} onClick={() => setLocale(l.code)} className={`flex w-full items-center justify-between rounded px-3 py-2 text-sm ${locale === l.code ? "bg-brand-50 text-brand-700 dark:bg-brand-900/30" : "hover:bg-zinc-50 dark:hover:bg-zinc-800"}`}>
                <span>{l.name}</span><code className="text-xs text-zinc-500">{l.code}</code>
              </button>
            ))}
          </div>
        </Card>
        <Card>
          <CardTitle>Translations · {locale}</CardTitle>
          <form
            className="mt-3 grid gap-2 md:grid-cols-[1fr_2fr_auto]"
            onSubmit={(e) => {
              e.preventDefault();
              save.mutate();
            }}
          >
            <Input placeholder="Key" value={draft.key} onChange={(e) => setDraft({ ...draft, key: e.target.value })} required />
            <Input placeholder="Translated value" value={draft.value} onChange={(e) => setDraft({ ...draft, value: e.target.value })} />
            <div className="flex gap-2">
              <Button type="button" variant="outline" onClick={() => autoTranslate.mutate(draft.key)}>Auto</Button>
              <Button type="submit">Save</Button>
            </div>
          </form>
          <table className="mt-5 w-full text-left text-sm">
            <thead className="border-b border-zinc-200 text-xs uppercase text-zinc-500 dark:border-zinc-800">
              <tr><th className="py-2">Key</th><th>Value</th><th>Context</th></tr>
            </thead>
            <tbody>
              {trns.data?.map((t) => (
                <tr key={t.id} className="border-b border-zinc-100 dark:border-zinc-800">
                  <td className="py-3 font-mono text-xs">{t.key}</td>
                  <td>{t.value || <span className="text-zinc-400">—</span>}</td>
                  <td className="text-xs text-zinc-500">{t.context}</td>
                </tr>
              ))}
              {!trns.data?.length && <tr><td colSpan={3} className="py-4 text-center text-zinc-400">No translations yet for `{locale}`.</td></tr>}
            </tbody>
          </table>
        </Card>
      </div>
    </>
  );
}
