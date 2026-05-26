// Shared types + helpers for the campaign module.
import type { TemplateRow, TemplateComponent } from "@/lib/whatsapp-templates";

export const CAMPAIGN_STATUS: Record<number, { label: string; cls: string }> = {
  1: { label: "Active", cls: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300" },
  3: { label: "Processing", cls: "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300" },
  5: { label: "Archived", cls: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300" },
  9: { label: "Aborted", cls: "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300" },
};

export interface Campaign {
  id: string;
  name: string;
  status: number;
  template_id: string | null;
  scheduled_at: string | null;
  data: Record<string, any>;
  queued?: number | null;
  sent?: number | null;
  failed?: number | null;
  expired?: number | null;
  created_at?: string;
}

export interface ContactGroup {
  id: string;
  name: string;
}

export interface ContactLabel {
  id: string;
  name: string;
  color?: string | null;
}

/**
 * Find how many distinct {{N}} placeholders exist in the template,
 * grouped by component (HEADER / BODY / BUTTONS[i]).
 */
export interface PlaceholderSlot {
  component: "HEADER" | "BODY" | "BUTTON";
  buttonIndex?: number;
  count: number;
}

export function templatePlaceholderSlots(template: TemplateRow | undefined | null): PlaceholderSlot[] {
  if (!template?.data?.components) return [];
  const out: PlaceholderSlot[] = [];
  const components = template.data.components;
  components.forEach((c: TemplateComponent) => {
    const type = (c.type || "").toUpperCase();
    if (type === "HEADER" && (c.format || "TEXT").toUpperCase() === "TEXT") {
      const count = (c.text?.match(/\{\{\d+\}\}/g) || []).length;
      if (count) out.push({ component: "HEADER", count });
    } else if (type === "BODY") {
      const count = (c.text?.match(/\{\{\d+\}\}/g) || []).length;
      if (count) out.push({ component: "BODY", count });
    } else if (type === "BUTTONS" && c.buttons) {
      c.buttons.forEach((b, i) => {
        const isUrl = (b.type || "").toUpperCase() === "URL";
        const url = b.url || "";
        if (isUrl && url.includes("{{1}}")) {
          out.push({ component: "BUTTON", buttonIndex: i, count: 1 });
        }
      });
    }
  });
  return out;
}

export function buildTemplateComponents(
  template: TemplateRow,
  values: Record<string, string>,
): Array<Record<string, any>> {
  // Reduce the slot map into the Meta `components` send-time array.
  const out: Array<Record<string, any>> = [];
  template.data?.components?.forEach((c: TemplateComponent, idx: number) => {
    const type = (c.type || "").toUpperCase();
    if (type === "BODY") {
      const count = (c.text?.match(/\{\{\d+\}\}/g) || []).length;
      if (!count) return;
      out.push({
        type: "body",
        parameters: Array.from({ length: count }, (_, i) => ({
          type: "text",
          text: values[`BODY:${i + 1}`] ?? "",
        })),
      });
    } else if (type === "HEADER") {
      const fmt = (c.format || "").toUpperCase();
      if (fmt === "TEXT") {
        const count = (c.text?.match(/\{\{\d+\}\}/g) || []).length;
        if (!count) return;
        out.push({
          type: "header",
          parameters: Array.from({ length: count }, (_, i) => ({
            type: "text",
            text: values[`HEADER:${i + 1}`] ?? "",
          })),
        });
      } else if (["IMAGE", "VIDEO", "DOCUMENT"].includes(fmt)) {
        const url = values[`HEADER_MEDIA_URL`];
        if (url) {
          out.push({
            type: "header",
            parameters: [{ type: fmt.toLowerCase(), [fmt.toLowerCase()]: { link: url } }],
          });
        }
      }
    } else if (type === "BUTTONS" && c.buttons) {
      c.buttons.forEach((b, i) => {
        const isUrl = (b.type || "").toUpperCase() === "URL";
        if (isUrl && (b.url || "").includes("{{1}}")) {
          out.push({
            type: "button",
            sub_type: "url",
            index: String(i),
            parameters: [{ type: "text", text: values[`BUTTON:${i}:1`] ?? "" }],
          });
        }
      });
    }
  });
  return out;
}
