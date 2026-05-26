"use client";

import { ExternalLink, Phone, Reply, Copy, PhoneCall } from "lucide-react";
import {
  formatTemplateBodyToHtml,
  type CarouselCard,
  type FormButton,
  type HeaderFormat,
  type TemplateForm,
} from "@/lib/whatsapp-templates";

function ButtonChip({ button }: { button: FormButton }) {
  const icon =
    button.type === "URL_BUTTON" || button.type === "DYNAMIC_URL_BUTTON" ? (
      <ExternalLink className="h-3.5 w-3.5" />
    ) : button.type === "PHONE_NUMBER" ? (
      <Phone className="h-3.5 w-3.5" />
    ) : button.type === "COPY_CODE" ? (
      <Copy className="h-3.5 w-3.5" />
    ) : button.type === "VOICE_CALL" ? (
      <PhoneCall className="h-3.5 w-3.5" />
    ) : (
      <Reply className="h-3.5 w-3.5" />
    );
  return (
    <button
      type="button"
      className="flex w-full items-center justify-center gap-1.5 rounded-md border border-emerald-200 bg-white px-3 py-1.5 text-sm font-medium text-emerald-700 transition hover:bg-emerald-50 dark:border-emerald-900 dark:bg-zinc-900 dark:text-emerald-300"
    >
      {icon}
      {button.text || <span className="italic opacity-50">button text</span>}
    </button>
  );
}

function HeaderPreview({ format, text, handle, link }: { format: HeaderFormat; text: string; handle?: string; link?: string }) {
  if (format === "NONE") return null;
  if (format === "TEXT") {
    return <div className="font-semibold text-zinc-900 dark:text-zinc-100">{text || <span className="italic opacity-50">Header text</span>}</div>;
  }
  if (format === "LOCATION") {
    return <div className="rounded-md bg-zinc-100 px-3 py-6 text-center text-sm text-zinc-500 dark:bg-zinc-800">[ Location ]</div>;
  }
  const label = format === "IMAGE" ? "Image" : format === "VIDEO" ? "Video" : "Document";
  return (
    <div className="rounded-md bg-zinc-100 px-3 py-6 text-center text-sm text-zinc-500 dark:bg-zinc-800">
      [ {label}{link ? ` · ${link}` : handle ? " · uploaded" : ""} ]
    </div>
  );
}

function CardPreview({ card }: { card: CarouselCard }) {
  return (
    <div className="min-w-[14rem] flex-shrink-0 space-y-2 rounded-md bg-white p-3 shadow-sm dark:bg-zinc-950">
      <HeaderPreview format={card.header_type.toUpperCase() as HeaderFormat} text="" handle={card.header_handle} link={card.header_link} />
      <div
        className="text-sm text-zinc-800 dark:text-zinc-200"
        dangerouslySetInnerHTML={{ __html: formatTemplateBodyToHtml(card.body || "Card body...") }}
      />
      <div className="grid gap-1.5">
        {card.buttons.map((b, i) => (
          <ButtonChip key={i} button={b} />
        ))}
      </div>
    </div>
  );
}

export function TemplatePreview({ form }: { form: TemplateForm }) {
  return (
    <div className="rounded-lg bg-[#e5ddd5] p-4 dark:bg-zinc-800">
      <div className="space-y-2 rounded-md bg-white p-3 shadow-sm dark:bg-zinc-900">
        {form.template_type === "header" ? (
          <>
            <HeaderPreview
              format={form.header_format}
              text={form.header_text}
              handle={form.header_handle}
              link={form.header_link}
            />
            <div
              className="whitespace-pre-wrap text-sm text-zinc-800 dark:text-zinc-200"
              dangerouslySetInnerHTML={{ __html: formatTemplateBodyToHtml(form.body || "Body text...") }}
            />
            {form.footer && <div className="text-xs text-zinc-500 dark:text-zinc-400">{form.footer}</div>}
            {form.buttons.length > 0 && (
              <div className="mt-2 grid gap-1.5">
                {form.buttons.map((b, i) => (
                  <ButtonChip key={i} button={b} />
                ))}
              </div>
            )}
          </>
        ) : (
          <>
            <div
              className="whitespace-pre-wrap text-sm text-zinc-800 dark:text-zinc-200"
              dangerouslySetInnerHTML={{ __html: formatTemplateBodyToHtml(form.carousel_body || "Carousel body text...") }}
            />
            <div className="-mx-1 mt-2 flex gap-2 overflow-x-auto px-1 pb-1">
              {form.cards.map((card, i) => (
                <CardPreview key={i} card={card} />
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
