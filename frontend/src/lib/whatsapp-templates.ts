// Shared types + helpers for the WhatsApp Templates module.
// Matches the structured form payload accepted by /api/v1/templates/from-form.

export type ButtonType =
  | "QUICK_REPLY"
  | "URL_BUTTON"
  | "DYNAMIC_URL_BUTTON"
  | "PHONE_NUMBER"
  | "COPY_CODE"
  | "VOICE_CALL";

export type Category = "MARKETING" | "UTILITY" | "AUTHENTICATION";

export type HeaderFormat = "NONE" | "TEXT" | "IMAGE" | "VIDEO" | "DOCUMENT" | "LOCATION";

export type CarouselHeaderType = "image" | "video";

export interface FormButton {
  type: ButtonType;
  text: string;
  url?: string;
  phone_number?: string;
  example?: string;
}

export interface CarouselCard {
  header_type: CarouselHeaderType;
  header_handle?: string;
  header_link?: string;
  body: string;
  body_examples: string[];
  buttons: FormButton[];
}

export interface TemplateForm {
  template_name: string;
  language: string;
  category: Category;
  template_type: "header" | "carousel";
  header_format: HeaderFormat;
  header_text: string;
  header_text_example: string;
  header_handle?: string;
  header_link?: string;
  body: string;
  body_examples: string[];
  footer: string;
  buttons: FormButton[];
  carousel_body: string;
  carousel_body_examples: string[];
  cards: CarouselCard[];
}

export interface TemplateRow {
  id: string;
  template_name: string;
  language: string | null;
  category: string | null;
  status: string | null;
  quality_score: string | null;
  rejected_reason?: string | null;
  data?: {
    components?: TemplateComponent[];
    form?: TemplateForm;
    body?: string;
    template_id?: string;
    [key: string]: unknown;
  };
  created_at?: string;
  updated_at?: string;
}

export interface TemplateComponent {
  type: string;
  format?: string;
  text?: string;
  buttons?: Array<{ type: string; text: string; url?: string; phone_number?: string; example?: string | string[] }>;
  example?: { header_text?: string[]; header_handle?: string[]; body_text?: string[][] };
  cards?: Array<{ components: TemplateComponent[] }>;
}

export const BUTTON_LIMITS: Record<ButtonType, number> = {
  QUICK_REPLY: 10,
  URL_BUTTON: 2,
  DYNAMIC_URL_BUTTON: 2,
  PHONE_NUMBER: 1,
  COPY_CODE: 1,
  VOICE_CALL: 1,
};
// Max 10 total buttons in a single template (Meta limit).
export const TOTAL_BUTTON_LIMIT = 10;

export const CATEGORY_OPTIONS: Category[] = ["MARKETING", "UTILITY"]; // AUTHENTICATION is managed on Meta

export const HEADER_FORMAT_OPTIONS: { value: HeaderFormat; label: string }[] = [
  { value: "NONE", label: "None" },
  { value: "TEXT", label: "Text" },
  { value: "IMAGE", label: "Image" },
  { value: "VIDEO", label: "Video" },
  { value: "DOCUMENT", label: "Document" },
  { value: "LOCATION", label: "Location" },
];

export const BUTTON_LABELS: Record<ButtonType, string> = {
  QUICK_REPLY: "Quick reply",
  URL_BUTTON: "URL",
  DYNAMIC_URL_BUTTON: "Dynamic URL",
  PHONE_NUMBER: "Phone number",
  COPY_CODE: "Copy code",
  VOICE_CALL: "Voice call",
};

export const VARIABLE_RE = /\{\{(\d+)\}\}/g;

export function extractVariables(text: string): number[] {
  if (!text) return [];
  const matches: number[] = [];
  let m: RegExpExecArray | null;
  const re = new RegExp(VARIABLE_RE.source, "g");
  while ((m = re.exec(text))) matches.push(Number(m[1]));
  return matches;
}

export function renumberVariables(text: string): string {
  if (!text) return text;
  let i = 0;
  return text.replace(/\{\{\d+\}\}/g, () => `{{${++i}}}`);
}

export function sanitizeTemplateName(name: string): string {
  return (name || "").toLowerCase().replace(/[^a-z0-9_]/g, "").slice(0, 512);
}

export function emptyForm(): TemplateForm {
  return {
    template_name: "",
    language: "en_US",
    category: "MARKETING",
    template_type: "header",
    header_format: "NONE",
    header_text: "",
    header_text_example: "",
    header_handle: "",
    header_link: "",
    body: "",
    body_examples: [],
    footer: "",
    buttons: [],
    carousel_body: "",
    carousel_body_examples: [],
    cards: [emptyCard(), emptyCard()],
  };
}

export function emptyCard(): CarouselCard {
  return {
    header_type: "image",
    header_handle: "",
    header_link: "",
    body: "",
    body_examples: [],
    buttons: [{ type: "QUICK_REPLY", text: "" }],
  };
}

export function emptyButton(type: ButtonType): FormButton {
  return { type, text: "" };
}

export function countButtonsByType(buttons: FormButton[]): Record<ButtonType, number> {
  const out: Record<ButtonType, number> = {
    QUICK_REPLY: 0,
    URL_BUTTON: 0,
    DYNAMIC_URL_BUTTON: 0,
    PHONE_NUMBER: 0,
    COPY_CODE: 0,
    VOICE_CALL: 0,
  };
  buttons.forEach((b) => {
    out[b.type] = (out[b.type] || 0) + 1;
  });
  return out;
}

export function canAddButton(buttons: FormButton[], type: ButtonType): boolean {
  if (buttons.length >= TOTAL_BUTTON_LIMIT) return false;
  const counts = countButtonsByType(buttons);
  // URL_BUTTON and DYNAMIC_URL_BUTTON share a limit of 2 combined.
  if (type === "URL_BUTTON" || type === "DYNAMIC_URL_BUTTON") {
    return counts.URL_BUTTON + counts.DYNAMIC_URL_BUTTON < BUTTON_LIMITS.URL_BUTTON;
  }
  return counts[type] < BUTTON_LIMITS[type];
}

export function statusBadgeClass(status?: string | null): string {
  if (status === "APPROVED") return "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300";
  if (status === "REJECTED") return "bg-rose-50 text-rose-700 dark:bg-rose-950 dark:text-rose-300";
  if (status === "PENDING") return "bg-amber-50 text-amber-700 dark:bg-amber-950 dark:text-amber-300";
  if (status === "IN_APPEAL") return "bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300";
  return "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300";
}

export function formatTemplateBodyToHtml(text: string): string {
  // WhatsApp Markdown: *bold*, _italic_, ~strike~, ```code```
  return (text || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/```([^`]+)```/g, "<code>$1</code>")
    .replace(/(^|\s)\*([^\s*][^*]*[^\s*]|\S)\*(?=\s|$)/g, "$1<strong>$2</strong>")
    .replace(/(^|\s)_([^\s_][^_]*[^\s_]|\S)_(?=\s|$)/g, "$1<em>$2</em>")
    .replace(/(^|\s)~([^\s~][^~]*[^\s~]|\S)~(?=\s|$)/g, "$1<s>$2</s>")
    .replace(/\n/g, "<br/>");
}

export function templateBodyText(template: TemplateRow): string {
  const components = template.data?.components ?? [];
  return components.find((c) => c.type?.toUpperCase() === "BODY")?.text ?? template.data?.body ?? "";
}

export function templateHeaderText(template: TemplateRow): string {
  const components = template.data?.components ?? [];
  return components.find((c) => c.type?.toUpperCase() === "HEADER")?.text ?? "";
}

export function templateFooterText(template: TemplateRow): string {
  const components = template.data?.components ?? [];
  return components.find((c) => c.type?.toUpperCase() === "FOOTER")?.text ?? "";
}

export function templateButtons(template: TemplateRow): Array<{ type: string; text: string }> {
  const components = template.data?.components ?? [];
  const buttonsComp = components.find((c) => c.type?.toUpperCase() === "BUTTONS");
  return (buttonsComp?.buttons ?? []).map((b) => ({ type: b.type || "QUICK_REPLY", text: b.text || "" }));
}

export interface MediaUploadResult {
  configured: boolean;
  success?: boolean;
  handle?: string;
  filename?: string;
  media_type?: string;
  mime_type?: string;
  size?: number;
  message?: string;
}
