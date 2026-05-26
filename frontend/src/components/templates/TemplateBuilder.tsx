"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Plus, Trash2, Upload, X } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { TemplatePreview } from "./TemplatePreview";
import {
  BUTTON_LABELS,
  BUTTON_LIMITS,
  CATEGORY_OPTIONS,
  HEADER_FORMAT_OPTIONS,
  canAddButton,
  emptyButton,
  emptyCard,
  emptyForm,
  extractVariables,
  renumberVariables,
  sanitizeTemplateName,
  type ButtonType,
  type CarouselCard,
  type Category,
  type FormButton,
  type HeaderFormat,
  type MediaUploadResult,
  type TemplateForm,
  type TemplateRow,
} from "@/lib/whatsapp-templates";

type Mode = "create" | "edit";

interface Props {
  mode: Mode;
  initial?: TemplateRow | null;
  onSaved: (saved: TemplateRow) => void;
  onSubmittedToMeta?: (saved: TemplateRow) => void;
}

function syncExamples(text: string, examples: string[]): string[] {
  const count = extractVariables(text).length;
  if (count === examples.length) return examples;
  const out = [...examples];
  if (out.length < count) {
    for (let i = out.length; i < count; i++) out.push("");
  } else {
    out.length = count;
  }
  return out;
}

function initialFormFromRow(row?: TemplateRow | null): TemplateForm {
  if (!row) return emptyForm();
  if (row.data?.form) return { ...emptyForm(), ...row.data.form };
  // Fall back to reconstructing from `components` (rough — covers basic shapes).
  const form = emptyForm();
  form.template_name = row.template_name;
  form.language = row.language || "en_US";
  form.category = (row.category as Category) || "MARKETING";
  const components = row.data?.components ?? [];
  const headerComp = components.find((c) => c.type?.toUpperCase() === "HEADER");
  if (headerComp) {
    form.header_format = (headerComp.format as HeaderFormat) || "NONE";
    if (form.header_format === "TEXT") {
      form.header_text = headerComp.text || "";
      form.header_text_example = headerComp.example?.header_text?.[0] || "";
    } else if (["IMAGE", "VIDEO", "DOCUMENT"].includes(form.header_format)) {
      form.header_handle = headerComp.example?.header_handle?.[0];
    }
  }
  const bodyComp = components.find((c) => c.type?.toUpperCase() === "BODY");
  if (bodyComp) {
    form.body = bodyComp.text || "";
    form.body_examples = bodyComp.example?.body_text?.[0] || [];
  }
  const footerComp = components.find((c) => c.type?.toUpperCase() === "FOOTER");
  if (footerComp) form.footer = footerComp.text || "";
  const buttonsComp = components.find((c) => c.type?.toUpperCase() === "BUTTONS");
  if (buttonsComp?.buttons?.length) {
    form.buttons = buttonsComp.buttons.map((b) => {
      const t = (b.type || "QUICK_REPLY").toUpperCase();
      const mapped: ButtonType =
        t === "URL"
          ? b.url?.includes("{{1}}")
            ? "DYNAMIC_URL_BUTTON"
            : "URL_BUTTON"
          : (t as ButtonType);
      return {
        type: mapped,
        text: b.text || "",
        url: b.url,
        phone_number: b.phone_number,
        example: Array.isArray(b.example) ? b.example[0] : (b.example as string | undefined),
      };
    });
  }
  return form;
}

// ----- inline sub-components -----

function FieldLabel({ children, hint }: { children: React.ReactNode; hint?: string }) {
  return (
    <div className="mb-1.5 flex items-baseline justify-between">
      <Label>{children}</Label>
      {hint && <span className="text-xs text-zinc-500">{hint}</span>}
    </div>
  );
}

function MediaUploader({
  mediaType,
  currentHandle,
  onUploaded,
}: {
  mediaType: "image" | "video" | "document";
  currentHandle?: string;
  onUploaded: (handle: string | undefined) => void;
}) {
  const [busy, setBusy] = useState(false);
  async function handle(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("media_type", mediaType);
    setBusy(true);
    try {
      const result = await api.upload<MediaUploadResult>("/api/v1/templates/upload-header-media", fd);
      if (result.configured === false) {
        toast.error(result.message ?? "Connect WhatsApp Cloud API first in Settings.");
        return;
      }
      if (!result.success || !result.handle) {
        toast.error("Meta rejected the upload. Check the file size/type.");
        return;
      }
      onUploaded(result.handle);
      toast.success(`${file.name} uploaded`);
    } catch (err: any) {
      toast.error(err?.detail ?? "Upload failed");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }
  const accept =
    mediaType === "image" ? "image/jpeg,image/png" : mediaType === "video" ? "video/mp4,video/3gpp" : ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.txt";
  return (
    <div className="flex items-center gap-2">
      <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-lg border border-zinc-300 bg-white px-3 text-sm font-medium hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900">
        <Upload className="h-4 w-4" />
        {busy ? "Uploading…" : currentHandle ? "Replace file" : "Upload file"}
        <input type="file" className="hidden" accept={accept} onChange={handle} disabled={busy} />
      </label>
      {currentHandle && (
        <span className="rounded bg-emerald-50 px-2 py-1 text-xs text-emerald-700">handle: {currentHandle.slice(0, 16)}…</span>
      )}
    </div>
  );
}

function ButtonRow({
  button,
  index,
  onChange,
  onRemove,
}: {
  button: FormButton;
  index: number;
  onChange: (b: FormButton) => void;
  onRemove: () => void;
}) {
  const typeLabel = BUTTON_LABELS[button.type];
  return (
    <div className="space-y-2 rounded-lg border border-zinc-200 p-3 dark:border-zinc-800">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-zinc-500">
          Button {index + 1} · {typeLabel}
        </span>
        <button type="button" className="text-rose-500 hover:text-rose-700" onClick={onRemove} title="Remove button">
          <X className="h-4 w-4" />
        </button>
      </div>
      <Input
        placeholder="Button label (max 25 chars)"
        maxLength={25}
        value={button.text}
        onChange={(e) => onChange({ ...button, text: e.target.value })}
      />
      {(button.type === "URL_BUTTON" || button.type === "DYNAMIC_URL_BUTTON") && (
        <>
          <Input
            placeholder={button.type === "DYNAMIC_URL_BUTTON" ? "https://example.com/{{1}}" : "https://example.com"}
            value={button.url || ""}
            onChange={(e) => onChange({ ...button, url: e.target.value })}
          />
          {button.type === "DYNAMIC_URL_BUTTON" && (
            <Input
              placeholder="Example value for {{1}}"
              value={button.example || ""}
              onChange={(e) => onChange({ ...button, example: e.target.value })}
            />
          )}
        </>
      )}
      {(button.type === "PHONE_NUMBER" || button.type === "VOICE_CALL") && (
        <Input
          placeholder="+919999999999"
          value={button.phone_number || ""}
          onChange={(e) => onChange({ ...button, phone_number: e.target.value })}
        />
      )}
      {button.type === "COPY_CODE" && (
        <Input
          placeholder="Code to copy, e.g. PROMO50"
          value={button.example || ""}
          onChange={(e) => onChange({ ...button, example: e.target.value })}
        />
      )}
    </div>
  );
}

function AddButtonRow({
  buttons,
  onAdd,
}: {
  buttons: FormButton[];
  onAdd: (type: ButtonType) => void;
}) {
  const types: ButtonType[] = ["QUICK_REPLY", "URL_BUTTON", "DYNAMIC_URL_BUTTON", "PHONE_NUMBER", "COPY_CODE", "VOICE_CALL"];
  return (
    <div className="flex flex-wrap gap-2">
      {types.map((t) => {
        const ok = canAddButton(buttons, t);
        return (
          <Button
            key={t}
            type="button"
            size="sm"
            variant="outline"
            disabled={!ok}
            onClick={() => onAdd(t)}
            title={ok ? `Add ${BUTTON_LABELS[t]} button` : `Limit reached (${BUTTON_LIMITS[t]} max)`}
          >
            <Plus className="h-3.5 w-3.5" /> {BUTTON_LABELS[t]}
          </Button>
        );
      })}
    </div>
  );
}

function CardEditor({
  card,
  index,
  total,
  onChange,
  onRemove,
}: {
  card: CarouselCard;
  index: number;
  total: number;
  onChange: (c: CarouselCard) => void;
  onRemove: () => void;
}) {
  const bodyVars = extractVariables(card.body);
  return (
    <div className="space-y-3 rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
      <div className="flex items-center justify-between">
        <h4 className="font-semibold">Card {index + 1}</h4>
        {total > 2 && (
          <button type="button" className="text-sm text-rose-500 hover:text-rose-700" onClick={onRemove}>
            Remove card
          </button>
        )}
      </div>
      <div>
        <FieldLabel>Header type</FieldLabel>
        <div className="flex gap-3 text-sm">
          {(["image", "video"] as const).map((t) => (
            <label key={t} className="inline-flex items-center gap-1.5">
              <input
                type="radio"
                checked={card.header_type === t}
                onChange={() => onChange({ ...card, header_type: t, header_handle: "" })}
              />
              {t}
            </label>
          ))}
        </div>
      </div>
      <div>
        <FieldLabel>Header media (uploaded to Meta)</FieldLabel>
        <MediaUploader
          mediaType={card.header_type}
          currentHandle={card.header_handle || undefined}
          onUploaded={(h) => onChange({ ...card, header_handle: h })}
        />
      </div>
      <div>
        <FieldLabel hint={`${card.body.length} / 1024`}>Card body</FieldLabel>
        <textarea
          className="min-h-24 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200 dark:border-zinc-700 dark:bg-zinc-900"
          placeholder="Card body, use {{1}}, {{2}} for variables"
          maxLength={1024}
          value={card.body}
          onChange={(e) =>
            onChange({
              ...card,
              body: e.target.value,
              body_examples: syncExamples(e.target.value, card.body_examples),
            })
          }
        />
      </div>
      {bodyVars.length > 0 && (
        <div className="space-y-2">
          <FieldLabel>Example values for variables</FieldLabel>
          {bodyVars.map((_, i) => (
            <Input
              key={i}
              placeholder={`Example for {{${i + 1}}}`}
              value={card.body_examples[i] || ""}
              onChange={(e) => {
                const next = [...card.body_examples];
                next[i] = e.target.value;
                onChange({ ...card, body_examples: next });
              }}
            />
          ))}
        </div>
      )}
      <div>
        <FieldLabel hint={`${card.buttons.length} / 2 buttons`}>Card buttons (1–2, shared across all cards)</FieldLabel>
        <div className="space-y-2">
          {card.buttons.map((b, bi) => (
            <ButtonRow
              key={bi}
              button={b}
              index={bi}
              onChange={(next) => {
                const buttons = [...card.buttons];
                buttons[bi] = next;
                onChange({ ...card, buttons });
              }}
              onRemove={() => {
                const buttons = card.buttons.filter((_, i) => i !== bi);
                onChange({ ...card, buttons });
              }}
            />
          ))}
        </div>
        {card.buttons.length < 2 && (
          <div className="mt-2">
            <AddButtonRow
              buttons={card.buttons}
              onAdd={(t) => onChange({ ...card, buttons: [...card.buttons, emptyButton(t)] })}
            />
          </div>
        )}
      </div>
    </div>
  );
}

// --- main builder ---

export function TemplateBuilder({ mode, initial, onSaved, onSubmittedToMeta }: Props) {
  const [form, setForm] = useState<TemplateForm>(() => initialFormFromRow(initial));

  useEffect(() => {
    setForm(initialFormFromRow(initial));
  }, [initial?.id]);

  const languages = useQuery({
    queryKey: ["template-languages"],
    queryFn: () => api.get<Array<{ language: string; code: string }>>("/api/v1/templates/languages"),
    staleTime: Infinity,
  });

  const save = useMutation({
    mutationFn: () =>
      mode === "create"
        ? api.post<TemplateRow>("/api/v1/templates/from-form", form)
        : api.put<TemplateRow>(`/api/v1/templates/from-form/${initial!.id}`, form),
    onSuccess: (row) => {
      toast.success(mode === "create" ? "Template saved locally" : "Template updated");
      onSaved(row);
    },
    onError: (e: any) => toast.error(e?.detail ?? "Save failed"),
  });

  const submitToMeta = useMutation({
    mutationFn: async () => {
      const saved =
        mode === "create"
          ? await api.post<TemplateRow>("/api/v1/templates/from-form", form)
          : await api.put<TemplateRow>(`/api/v1/templates/from-form/${initial!.id}`, form);
      const result = await api.post<{ success?: boolean; configured?: boolean; response?: { error?: { message?: string } }; message?: string }>(
        `/api/v1/templates/${saved.id}/submit-to-meta`,
      );
      return { saved, result };
    },
    onSuccess: ({ saved, result }) => {
      if (result.configured === false) {
        toast.error(result.message ?? "Connect WhatsApp Cloud API in Settings first.");
      } else if (!result.success) {
        const err = result.response?.error?.message ?? "Meta rejected the template.";
        toast.error(err);
      } else {
        toast.success("Submitted to Meta for review");
      }
      (onSubmittedToMeta ?? onSaved)(saved);
    },
    onError: (e: any) => toast.error(e?.detail ?? "Submit failed"),
  });

  const bodyVars = useMemo(() => extractVariables(form.body), [form.body]);
  const carouselBodyVars = useMemo(() => extractVariables(form.carousel_body), [form.carousel_body]);

  function updateButtons(updater: (buttons: FormButton[]) => FormButton[]) {
    setForm((f) => ({ ...f, buttons: updater(f.buttons) }));
  }

  function updateCard(i: number, c: CarouselCard) {
    setForm((f) => {
      const cards = [...f.cards];
      cards[i] = c;
      return { ...f, cards };
    });
  }

  const blocked =
    !form.template_name.trim() ||
    (form.template_type === "header" && !form.body.trim()) ||
    (form.template_type === "carousel" && (!form.carousel_body.trim() || form.cards.length < 2));

  return (
    <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,360px)]">
      <Card>
        <CardTitle className="mb-1">{mode === "create" ? "Build template" : "Edit template"}</CardTitle>
        <CardDescription className="mb-4">
          Variables use double braces — e.g. <code>{`{{1}}`}</code>. Examples are required for every variable so Meta can review.
        </CardDescription>

        <form
          className="space-y-5"
          onSubmit={(e) => {
            e.preventDefault();
          }}
        >
          {/* row 1: name + language + category */}
          <div className="grid gap-3 md:grid-cols-3">
            <div>
              <FieldLabel hint="a-z, 0-9, _">Template name</FieldLabel>
              <Input
                placeholder="e.g. order_ready"
                value={form.template_name}
                onChange={(e) => setForm({ ...form, template_name: sanitizeTemplateName(e.target.value) })}
                required
              />
            </div>
            <div>
              <FieldLabel>Language</FieldLabel>
              <select
                className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                value={form.language}
                onChange={(e) => setForm({ ...form, language: e.target.value })}
              >
                {(languages.data ?? [{ language: "English (US)", code: "en_US" }]).map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.language} ({l.code})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <FieldLabel>Category</FieldLabel>
              <select
                className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value as Category })}
              >
                {CATEGORY_OPTIONS.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* template type */}
          <div>
            <FieldLabel>Template type</FieldLabel>
            <div className="flex gap-4 text-sm">
              {(["header", "carousel"] as const).map((t) => (
                <label key={t} className="inline-flex items-center gap-1.5">
                  <input
                    type="radio"
                    checked={form.template_type === t}
                    onChange={() => setForm({ ...form, template_type: t })}
                  />
                  {t === "header" ? "Standard (header / body / buttons)" : "Carousel"}
                </label>
              ))}
            </div>
          </div>

          {form.template_type === "header" ? (
            <>
              {/* header */}
              <div>
                <FieldLabel>Header format (optional)</FieldLabel>
                <select
                  className="h-10 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm dark:border-zinc-700 dark:bg-zinc-900"
                  value={form.header_format}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      header_format: e.target.value as HeaderFormat,
                      header_handle: "",
                      header_link: "",
                      header_text: "",
                      header_text_example: "",
                    })
                  }
                >
                  {HEADER_FORMAT_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </select>
              </div>
              {form.header_format === "TEXT" && (
                <>
                  <div>
                    <FieldLabel hint="Max 60 chars">Header text</FieldLabel>
                    <Input
                      maxLength={60}
                      value={form.header_text}
                      onChange={(e) => setForm({ ...form, header_text: e.target.value })}
                    />
                  </div>
                  {form.header_text.includes("{{1}}") && (
                    <div>
                      <FieldLabel>Example for header variable</FieldLabel>
                      <Input
                        value={form.header_text_example}
                        onChange={(e) => setForm({ ...form, header_text_example: e.target.value })}
                      />
                    </div>
                  )}
                </>
              )}
              {(form.header_format === "IMAGE" || form.header_format === "VIDEO" || form.header_format === "DOCUMENT") && (
                <div>
                  <FieldLabel>Header media (uploaded to Meta)</FieldLabel>
                  <MediaUploader
                    mediaType={form.header_format.toLowerCase() as "image" | "video" | "document"}
                    currentHandle={form.header_handle || undefined}
                    onUploaded={(h) => setForm({ ...form, header_handle: h })}
                  />
                </div>
              )}

              {/* body */}
              <div>
                <FieldLabel hint={`${form.body.length} / 1024`}>Body</FieldLabel>
                <textarea
                  className="min-h-32 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200 dark:border-zinc-700 dark:bg-zinc-900"
                  placeholder="Hi {{1}}, your order {{2}} is ready."
                  maxLength={1024}
                  value={form.body}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      body: e.target.value,
                      body_examples: syncExamples(e.target.value, form.body_examples),
                    })
                  }
                />
                <div className="mt-1 flex gap-2 text-xs text-zinc-500">
                  <button
                    type="button"
                    className="rounded border border-zinc-300 px-1.5 py-0.5 hover:bg-zinc-50"
                    onClick={() =>
                      setForm({
                        ...form,
                        body: renumberVariables(form.body + `{{${bodyVars.length + 1}}}`),
                        body_examples: [...form.body_examples, ""],
                      })
                    }
                  >
                    + variable
                  </button>
                </div>
              </div>
              {bodyVars.length > 0 && (
                <div className="space-y-2">
                  <FieldLabel>Example values for body variables</FieldLabel>
                  {bodyVars.map((_, i) => (
                    <Input
                      key={i}
                      placeholder={`Example for {{${i + 1}}}`}
                      value={form.body_examples[i] || ""}
                      onChange={(e) => {
                        const next = [...form.body_examples];
                        next[i] = e.target.value;
                        setForm({ ...form, body_examples: next });
                      }}
                    />
                  ))}
                </div>
              )}

              {/* footer */}
              <div>
                <FieldLabel hint={`${form.footer.length} / 60`}>Footer (optional)</FieldLabel>
                <Input maxLength={60} value={form.footer} onChange={(e) => setForm({ ...form, footer: e.target.value })} />
              </div>

              {/* buttons */}
              <div>
                <FieldLabel hint={`${form.buttons.length} / 10 buttons`}>Buttons (optional)</FieldLabel>
                <div className="space-y-2">
                  {form.buttons.map((b, i) => (
                    <ButtonRow
                      key={i}
                      button={b}
                      index={i}
                      onChange={(next) =>
                        updateButtons((bs) => {
                          const out = [...bs];
                          out[i] = next;
                          return out;
                        })
                      }
                      onRemove={() => updateButtons((bs) => bs.filter((_, idx) => idx !== i))}
                    />
                  ))}
                </div>
                <div className="mt-2">
                  <AddButtonRow
                    buttons={form.buttons}
                    onAdd={(t) => updateButtons((bs) => [...bs, emptyButton(t)])}
                  />
                </div>
              </div>
            </>
          ) : (
            <>
              {/* carousel body */}
              <div>
                <FieldLabel hint={`${form.carousel_body.length} / 1024`}>Carousel body</FieldLabel>
                <textarea
                  className="min-h-24 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-200 dark:border-zinc-700 dark:bg-zinc-900"
                  placeholder="Top text shown above the carousel cards"
                  maxLength={1024}
                  value={form.carousel_body}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      carousel_body: e.target.value,
                      carousel_body_examples: syncExamples(e.target.value, form.carousel_body_examples),
                    })
                  }
                />
              </div>
              {carouselBodyVars.length > 0 && (
                <div className="space-y-2">
                  <FieldLabel>Example values for carousel body</FieldLabel>
                  {carouselBodyVars.map((_, i) => (
                    <Input
                      key={i}
                      placeholder={`Example for {{${i + 1}}}`}
                      value={form.carousel_body_examples[i] || ""}
                      onChange={(e) => {
                        const next = [...form.carousel_body_examples];
                        next[i] = e.target.value;
                        setForm({ ...form, carousel_body_examples: next });
                      }}
                    />
                  ))}
                </div>
              )}

              {/* cards */}
              <div className="space-y-3">
                {form.cards.map((card, i) => (
                  <CardEditor
                    key={i}
                    card={card}
                    index={i}
                    total={form.cards.length}
                    onChange={(next) => updateCard(i, next)}
                    onRemove={() => setForm({ ...form, cards: form.cards.filter((_, idx) => idx !== i) })}
                  />
                ))}
                {form.cards.length < 10 && (
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => setForm({ ...form, cards: [...form.cards, emptyCard()] })}
                  >
                    <Plus className="h-4 w-4" /> Add card
                  </Button>
                )}
              </div>
            </>
          )}

          {/* actions */}
          <div className="flex flex-wrap gap-2 border-t border-zinc-200 pt-4 dark:border-zinc-800">
            <Button type="button" disabled={blocked || save.isPending} onClick={() => save.mutate()}>
              {mode === "create" ? "Save draft" : "Save changes"}
            </Button>
            <Button
              type="button"
              variant="secondary"
              disabled={blocked || submitToMeta.isPending}
              onClick={() => submitToMeta.mutate()}
            >
              {mode === "create" ? "Save & submit to Meta" : "Save & re-submit to Meta"}
            </Button>
          </div>
        </form>
      </Card>

      <div className="sticky top-4 space-y-2">
        <Card>
          <CardTitle className="mb-3">Preview</CardTitle>
          <TemplatePreview form={form} />
        </Card>
      </div>
    </div>
  );
}
