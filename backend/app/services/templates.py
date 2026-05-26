"""Build Meta WhatsApp template `components` from a structured form payload.

Mirrors the behaviour of the old Laravel `WhatsAppTemplateEngine::createOrUpdateTemplate`
including header (text/image/video/document/location), body with numbered
variables + examples, footer, buttons (QUICK_REPLY, URL, DYNAMIC_URL_BUTTON,
PHONE_NUMBER, COPY_CODE, VOICE_CALL), and carousel templates.
"""
from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

# Full WhatsApp template language list (matches old Laravel languages.php).
LANGUAGES: list[dict[str, str]] = [
    {"language": "Afrikaans", "code": "af"},
    {"language": "Albanian", "code": "sq"},
    {"language": "Arabic", "code": "ar"},
    {"language": "Azerbaijani", "code": "az"},
    {"language": "Bengali", "code": "bn"},
    {"language": "Bulgarian", "code": "bg"},
    {"language": "Catalan", "code": "ca"},
    {"language": "Chinese (Simplified)", "code": "zh_CN"},
    {"language": "Chinese (Traditional - Hong Kong)", "code": "zh_HK"},
    {"language": "Chinese (Traditional - Taiwan)", "code": "zh_TW"},
    {"language": "Croatian", "code": "hr"},
    {"language": "Czech", "code": "cs"},
    {"language": "Danish", "code": "da"},
    {"language": "Dutch", "code": "nl"},
    {"language": "English", "code": "en"},
    {"language": "English (UK)", "code": "en_GB"},
    {"language": "English (US)", "code": "en_US"},
    {"language": "Estonian", "code": "et"},
    {"language": "Filipino", "code": "fil"},
    {"language": "Finnish", "code": "fi"},
    {"language": "French", "code": "fr"},
    {"language": "Georgian", "code": "ka"},
    {"language": "German", "code": "de"},
    {"language": "Greek", "code": "el"},
    {"language": "Gujarati", "code": "gu"},
    {"language": "Hebrew", "code": "he"},
    {"language": "Hindi", "code": "hi"},
    {"language": "Hungarian", "code": "hu"},
    {"language": "Indonesian", "code": "id"},
    {"language": "Irish", "code": "ga"},
    {"language": "Italian", "code": "it"},
    {"language": "Japanese", "code": "ja"},
    {"language": "Kannada", "code": "kn"},
    {"language": "Kazakh", "code": "kk"},
    {"language": "Korean", "code": "ko"},
    {"language": "Kyrgyz", "code": "ky"},
    {"language": "Lao", "code": "lo"},
    {"language": "Latvian", "code": "lv"},
    {"language": "Lithuanian", "code": "lt"},
    {"language": "Macedonian", "code": "mk"},
    {"language": "Malay", "code": "ms"},
    {"language": "Malayalam", "code": "ml"},
    {"language": "Marathi", "code": "mr"},
    {"language": "Norwegian", "code": "nb"},
    {"language": "Persian", "code": "fa"},
    {"language": "Polish", "code": "pl"},
    {"language": "Portuguese (Brazil)", "code": "pt_BR"},
    {"language": "Portuguese (Portugal)", "code": "pt_PT"},
    {"language": "Punjabi", "code": "pa"},
    {"language": "Romanian", "code": "ro"},
    {"language": "Russian", "code": "ru"},
    {"language": "Serbian", "code": "sr"},
    {"language": "Slovak", "code": "sk"},
    {"language": "Slovenian", "code": "sl"},
    {"language": "Spanish", "code": "es"},
    {"language": "Spanish (Mexico)", "code": "es_MX"},
    {"language": "Swahili", "code": "sw"},
    {"language": "Swedish", "code": "sv"},
    {"language": "Tamil", "code": "ta"},
    {"language": "Telugu", "code": "te"},
    {"language": "Thai", "code": "th"},
    {"language": "Turkish", "code": "tr"},
    {"language": "Ukrainian", "code": "uk"},
    {"language": "Urdu", "code": "ur"},
    {"language": "Uzbek", "code": "uz"},
    {"language": "Vietnamese", "code": "vi"},
    {"language": "Zulu", "code": "zu"},
]


_VARIABLE_RE = re.compile(r"\{\{(\d+)\}\}")


def extract_variables(text: str) -> list[int]:
    """Return the ordered list of variable indices used in `text` (e.g. [1,2,3])."""
    if not text:
        return []
    return [int(m.group(1)) for m in _VARIABLE_RE.finditer(text)]


def renumber_variables(text: str) -> str:
    """Rewrite {{N}} occurrences as {{1}}, {{2}}, ... in order of appearance."""
    if not text:
        return text
    counter = {"i": 0}

    def _repl(_m: re.Match[str]) -> str:
        counter["i"] += 1
        return f"{{{{{counter['i']}}}}}"

    return _VARIABLE_RE.sub(_repl, text)


class FormButton(BaseModel):
    type: Literal[
        "QUICK_REPLY",
        "URL_BUTTON",
        "DYNAMIC_URL_BUTTON",
        "PHONE_NUMBER",
        "COPY_CODE",
        "VOICE_CALL",
    ]
    text: str = ""
    url: str | None = None
    phone_number: str | None = None
    example: str | None = None


class CarouselCard(BaseModel):
    header_type: Literal["image", "video"] = "image"
    header_handle: str | None = None
    header_link: str | None = None
    body: str = ""
    body_examples: list[str] = Field(default_factory=list)
    buttons: list[FormButton] = Field(default_factory=list)


class TemplateForm(BaseModel):
    template_name: str
    language: str = "en_US"
    category: Literal["MARKETING", "UTILITY", "AUTHENTICATION"] = "MARKETING"
    template_type: Literal["header", "carousel"] = "header"

    # Header (template_type == "header")
    header_format: Literal["NONE", "TEXT", "IMAGE", "VIDEO", "DOCUMENT", "LOCATION"] = "NONE"
    header_text: str = ""
    header_text_example: str | None = None
    header_handle: str | None = None
    header_link: str | None = None
    body: str = ""
    body_examples: list[str] = Field(default_factory=list)
    footer: str = ""
    buttons: list[FormButton] = Field(default_factory=list)

    # Carousel (template_type == "carousel")
    carousel_body: str = ""
    carousel_body_examples: list[str] = Field(default_factory=list)
    cards: list[CarouselCard] = Field(default_factory=list)


def _button_to_meta(b: FormButton) -> dict[str, Any]:
    """Convert one FormButton into a Meta button JSON object."""
    btn: dict[str, Any] = {"text": b.text.strip()}
    if b.type == "QUICK_REPLY":
        btn["type"] = "QUICK_REPLY"
    elif b.type == "URL_BUTTON":
        btn["type"] = "URL"
        btn["url"] = (b.url or "").strip()
        if b.example:
            btn["example"] = [b.example.strip()]
    elif b.type == "DYNAMIC_URL_BUTTON":
        btn["type"] = "URL"
        # Append {{1}} to make the URL dynamic if it isn't already
        raw_url = (b.url or "").strip()
        if "{{1}}" not in raw_url:
            raw_url = raw_url.rstrip("/") + "/{{1}}"
        btn["url"] = raw_url
        btn["example"] = [b.example.strip() if b.example else ""]
    elif b.type == "PHONE_NUMBER":
        btn["type"] = "PHONE_NUMBER"
        btn["phone_number"] = (b.phone_number or "").strip()
    elif b.type == "VOICE_CALL":
        btn["type"] = "VOICE_CALL"
        btn["phone_number"] = (b.phone_number or "").strip()
    elif b.type == "COPY_CODE":
        btn["type"] = "COPY_CODE"
        btn["example"] = (b.example or "").strip()
    return btn


def build_components(form: TemplateForm) -> list[dict[str, Any]]:
    """Produce the Meta `components` array for the given template form payload.

    Raises ValueError on missing required fields so the caller can return a 400.
    """
    components: list[dict[str, Any]] = []

    if form.template_type == "header":
        # HEADER component (optional)
        if form.header_format == "TEXT":
            text = (form.header_text or "").strip()
            if not text:
                raise ValueError("header_text_required_when_header_format_is_text")
            header: dict[str, Any] = {"type": "HEADER", "format": "TEXT", "text": text}
            # A header text may contain at most one variable, which needs a single example.
            if "{{1}}" in text:
                if not form.header_text_example:
                    raise ValueError("header_text_example_required")
                header["example"] = {"header_text": [form.header_text_example.strip()]}
            components.append(header)
        elif form.header_format in {"IMAGE", "VIDEO", "DOCUMENT"}:
            if not form.header_handle:
                raise ValueError("header_handle_required_for_media_header")
            components.append(
                {
                    "type": "HEADER",
                    "format": form.header_format,
                    "example": {"header_handle": [form.header_handle]},
                }
            )
        elif form.header_format == "LOCATION":
            components.append({"type": "HEADER", "format": "LOCATION"})

        # BODY component (required)
        body_text = (form.body or "").strip()
        if not body_text:
            raise ValueError("body_required")
        body_indices = extract_variables(body_text)
        body_comp: dict[str, Any] = {"type": "BODY", "text": body_text}
        if body_indices:
            examples = list(form.body_examples or [])
            if len(examples) < len(body_indices):
                raise ValueError("body_examples_required_for_each_variable")
            body_comp["example"] = {"body_text": [[e.strip() for e in examples[: len(body_indices)]]]}
        components.append(body_comp)

        # FOOTER component (optional)
        if (form.footer or "").strip():
            components.append({"type": "FOOTER", "text": form.footer.strip()})

        # BUTTONS component (optional)
        if form.buttons:
            components.append(
                {
                    "type": "BUTTONS",
                    "buttons": [_button_to_meta(b) for b in form.buttons],
                }
            )

    elif form.template_type == "carousel":
        carousel_body = (form.carousel_body or "").strip()
        if not carousel_body:
            raise ValueError("carousel_body_required")
        if not form.cards or len(form.cards) < 2:
            raise ValueError("carousel_requires_at_least_two_cards")

        body_indices = extract_variables(carousel_body)
        body_comp: dict[str, Any] = {"type": "BODY", "text": carousel_body}
        if body_indices:
            examples = list(form.carousel_body_examples or [])
            if len(examples) < len(body_indices):
                raise ValueError("carousel_body_examples_required_for_each_variable")
            body_comp["example"] = {"body_text": [[e.strip() for e in examples[: len(body_indices)]]]}
        components.append(body_comp)

        card_components: list[dict[str, Any]] = []
        for index, card in enumerate(form.cards):
            if card.header_type not in {"image", "video"}:
                raise ValueError(f"card_{index}_invalid_header_type")
            if not card.header_handle:
                raise ValueError(f"card_{index}_header_handle_required")
            card_body = (card.body or "").strip()
            if not card_body:
                raise ValueError(f"card_{index}_body_required")
            card_indices = extract_variables(card_body)
            card_body_comp: dict[str, Any] = {"type": "BODY", "text": card_body}
            if card_indices:
                examples = list(card.body_examples or [])
                if len(examples) < len(card_indices):
                    raise ValueError(f"card_{index}_examples_required")
                card_body_comp["example"] = {"body_text": [[e.strip() for e in examples[: len(card_indices)]]]}
            buttons = [_button_to_meta(b) for b in card.buttons]
            if not buttons:
                raise ValueError(f"card_{index}_requires_at_least_one_button")
            if len(buttons) > 2:
                raise ValueError(f"card_{index}_max_two_buttons")
            card_components.append(
                {
                    "components": [
                        {
                            "type": "HEADER",
                            "format": card.header_type.upper(),
                            "example": {"header_handle": [card.header_handle]},
                        },
                        card_body_comp,
                        {"type": "BUTTONS", "buttons": buttons},
                    ]
                }
            )
        components.append({"type": "CAROUSEL", "cards": card_components})

    return components


def validate_template_name(name: str) -> str:
    """Meta requires lowercase a-z, 0-9, underscores. Match old Laravel sanitizer."""
    cleaned = re.sub(r"[^a-z0-9_]", "", (name or "").lower())
    if not cleaned:
        raise ValueError("template_name_invalid")
    if len(cleaned) > 512:
        raise ValueError("template_name_too_long")
    return cleaned
