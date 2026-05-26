"""Unit tests for the Meta `components` builder used by /api/v1/templates/from-form.

These exercise the same shapes the old Laravel WhatsAppTemplateEngine produces:
header (text/image/video/document/location), body + variable examples, footer,
all button types, and carousel.
"""
from __future__ import annotations

import pytest

from app.services.templates import (
    TemplateForm,
    build_components,
    extract_variables,
    validate_template_name,
)


def _form(**overrides) -> TemplateForm:
    base = {
        "template_name": "order_ready",
        "language": "en_US",
        "category": "MARKETING",
        "template_type": "header",
        "header_format": "NONE",
        "header_text": "",
        "header_text_example": "",
        "body": "Hi {{1}}, your order {{2}} is ready.",
        "body_examples": ["Teja", "#1001"],
        "footer": "",
        "buttons": [],
        "carousel_body": "",
        "carousel_body_examples": [],
        "cards": [],
    }
    base.update(overrides)
    return TemplateForm(**base)


def test_extract_variables_in_order():
    assert extract_variables("Hi {{1}}, your order {{2}} is ready") == [1, 2]
    assert extract_variables("") == []


def test_validate_template_name_strips_invalid_chars():
    assert validate_template_name("Order Ready 2026!") == "orderready2026"
    with pytest.raises(ValueError):
        validate_template_name("!!!")


def test_body_only_template():
    components = build_components(_form())
    assert len(components) == 1
    body = components[0]
    assert body["type"] == "BODY"
    assert body["text"].startswith("Hi {{1}}")
    assert body["example"]["body_text"] == [["Teja", "#1001"]]


def test_body_missing_examples_raises():
    with pytest.raises(ValueError):
        build_components(_form(body_examples=["only_one"]))


def test_text_header_with_variable_and_example():
    components = build_components(
        _form(
            header_format="TEXT",
            header_text="Special offer for {{1}}",
            header_text_example="Teja",
        )
    )
    header = components[0]
    assert header == {
        "type": "HEADER",
        "format": "TEXT",
        "text": "Special offer for {{1}}",
        "example": {"header_text": ["Teja"]},
    }


def test_image_header_requires_handle():
    with pytest.raises(ValueError):
        build_components(_form(header_format="IMAGE"))
    components = build_components(_form(header_format="IMAGE", header_handle="HANDLE_abc"))
    assert components[0] == {
        "type": "HEADER",
        "format": "IMAGE",
        "example": {"header_handle": ["HANDLE_abc"]},
    }


def test_location_header_emits_format_only():
    components = build_components(_form(header_format="LOCATION"))
    assert components[0] == {"type": "HEADER", "format": "LOCATION"}


def test_footer_included_when_present():
    components = build_components(_form(footer="Reply STOP to opt out."))
    footer = next(c for c in components if c["type"] == "FOOTER")
    assert footer["text"] == "Reply STOP to opt out."


def test_quick_reply_button():
    components = build_components(
        _form(
            buttons=[
                {"type": "QUICK_REPLY", "text": "Yes"},
                {"type": "QUICK_REPLY", "text": "No"},
            ]
        )
    )
    buttons = next(c for c in components if c["type"] == "BUTTONS")["buttons"]
    assert buttons == [
        {"type": "QUICK_REPLY", "text": "Yes"},
        {"type": "QUICK_REPLY", "text": "No"},
    ]


def test_url_button_static_and_dynamic():
    components = build_components(
        _form(
            buttons=[
                {"type": "URL_BUTTON", "text": "Visit", "url": "https://shop.example.com"},
                {
                    "type": "DYNAMIC_URL_BUTTON",
                    "text": "Track",
                    "url": "https://shop.example.com/orders",
                    "example": "123",
                },
            ]
        )
    )
    buttons = next(c for c in components if c["type"] == "BUTTONS")["buttons"]
    assert buttons[0] == {"type": "URL", "text": "Visit", "url": "https://shop.example.com"}
    # Dynamic URL appends {{1}} and emits example array
    assert buttons[1]["type"] == "URL"
    assert buttons[1]["url"].endswith("/{{1}}")
    assert buttons[1]["example"] == ["123"]


def test_phone_voice_copy_buttons():
    components = build_components(
        _form(
            buttons=[
                {"type": "PHONE_NUMBER", "text": "Call us", "phone_number": "+918888888888"},
                {"type": "VOICE_CALL", "text": "Voice", "phone_number": "+918888888888"},
                {"type": "COPY_CODE", "text": "Copy", "example": "PROMO50"},
            ]
        )
    )
    buttons = next(c for c in components if c["type"] == "BUTTONS")["buttons"]
    assert buttons[0] == {"type": "PHONE_NUMBER", "text": "Call us", "phone_number": "+918888888888"}
    assert buttons[1] == {"type": "VOICE_CALL", "text": "Voice", "phone_number": "+918888888888"}
    assert buttons[2] == {"type": "COPY_CODE", "text": "Copy", "example": "PROMO50"}


def test_carousel_requires_two_cards():
    with pytest.raises(ValueError):
        build_components(
            _form(
                template_type="carousel",
                carousel_body="Browse",
                cards=[
                    {
                        "header_type": "image",
                        "header_handle": "H1",
                        "body": "card body",
                        "body_examples": [],
                        "buttons": [{"type": "QUICK_REPLY", "text": "Yes"}],
                    }
                ],
            )
        )


def test_carousel_emits_carousel_component():
    components = build_components(
        _form(
            template_type="carousel",
            carousel_body="Browse our collection",
            cards=[
                {
                    "header_type": "image",
                    "header_handle": "H1",
                    "body": "Card one body",
                    "body_examples": [],
                    "buttons": [{"type": "QUICK_REPLY", "text": "Like"}],
                },
                {
                    "header_type": "video",
                    "header_handle": "H2",
                    "body": "Card two body",
                    "body_examples": [],
                    "buttons": [{"type": "QUICK_REPLY", "text": "Like"}],
                },
            ],
        )
    )
    types = [c["type"] for c in components]
    assert "CAROUSEL" in types
    carousel = next(c for c in components if c["type"] == "CAROUSEL")
    assert len(carousel["cards"]) == 2
    first_card_components = carousel["cards"][0]["components"]
    types_in_card = [c["type"] for c in first_card_components]
    assert types_in_card == ["HEADER", "BODY", "BUTTONS"]
    assert first_card_components[0]["format"] == "IMAGE"
    assert first_card_components[0]["example"]["header_handle"] == ["H1"]
