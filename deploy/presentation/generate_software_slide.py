#!/usr/bin/env python3
"""Generate software integration slide for S.Y.N.A.P.S.E presentation."""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

OUT = Path(__file__).resolve().parent / "software-integration-slide.pptx"

BG = RGBColor(10, 10, 20)
ACCENT = RGBColor(129, 140, 248)
WHITE = RGBColor(255, 255, 255)
MUTED = RGBColor(180, 185, 210)

SECTIONS = [
    (
        "Arduino Bridge",
        [
            "Serial връзка с Arduino (USB, 115200 baud)",
            "Команди 1–8 → управление на разпрашители",
            "Async read с timeout (~600 ms) за стабилен отговор",
            "Python ↔ Arduino: hardware abstraction layer",
        ],
    ),
    (
        "Google OAuth 2.0",
        [
            "Вход с Google акаунт (без локална парола)",
            "OAuth state token срещу CSRF атаки",
            "Auto-create потребител в SQLite база",
            "Redirect URI: production URL през Cloudflare",
        ],
    ),
    (
        "Twilio SMS + 2FA",
        [
            "Двустепенна автентикация след login",
            "6-цифрен код, валиден 5 минути",
            "SMS през Twilio REST API",
            "Fallback: код в server log (dev режим)",
        ],
    ),
    (
        "CAPTCHA",
        [
            "Математическа CAPTCHA при login/register",
            "Отговорът се пази в server session",
            "One-time validation → защита от bots",
            "Лека имплементация без външни услуги",
        ],
    ),
    (
        "Cloudflare Tunnel",
        [
            "Постоянен URL: diplomaproject.synapse-direct.net",
            "Outbound-only — без port forwarding",
            "HTTPS + custom offline error page",
            "Достъп от всяка мрежа (QR code ready)",
        ],
    ),
]


def set_slide_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_title(slide):
    box = slide.shapes.add_textbox(Inches(0.55), Inches(0.35), Inches(12.2), Inches(0.9))
    tf = box.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    p.text = "Software Architecture — Key Integrations"
    p.font.size = Pt(30)
    p.font.bold = True
    p.font.color.rgb = WHITE

    sub = tf.add_paragraph()
    sub.text = "Backend modules in FastAPI · S.Y.N.A.P.S.E"
    sub.font.size = Pt(14)
    sub.font.color.rgb = ACCENT


def add_footer(slide):
    box = slide.shapes.add_textbox(Inches(0.55), Inches(6.85), Inches(12.2), Inches(0.35))
    p = box.text_frame.paragraphs[0]
    p.text = "Stack: Python · FastAPI · SQLite · OpenCV · YOLO · DeepFace · Arduino"
    p.font.size = Pt(11)
    p.font.color.rgb = MUTED


def add_sections(slide):
    left = 0.55
    top = 1.35
    col_w = 2.35
    row_h = 2.45
    gap_x = 0.18
    gap_y = 0.18

    for idx, (title, bullets) in enumerate(SECTIONS):
        row = idx // 3
        col = idx % 3
        x = left + col * (col_w + gap_x)
        y = top + row * (row_h + gap_y)

        card = slide.shapes.add_shape(1, Inches(x), Inches(y), Inches(col_w), Inches(row_h))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor(20, 24, 54)
        card.line.color.rgb = RGBColor(80, 90, 140)

        title_box = slide.shapes.add_textbox(Inches(x + 0.12), Inches(y + 0.1), Inches(col_w - 0.24), Inches(0.45))
        tp = title_box.text_frame.paragraphs[0]
        tp.text = title
        tp.font.size = Pt(14)
        tp.font.bold = True
        tp.font.color.rgb = ACCENT

        body = slide.shapes.add_textbox(Inches(x + 0.12), Inches(y + 0.5), Inches(col_w - 0.24), Inches(1.85))
        tf = body.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = MSO_ANCHOR.TOP
        tf.clear()
        for i, bullet in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = bullet
            p.level = 0
            p.font.size = Pt(10.5)
            p.font.color.rgb = MUTED
            p.space_after = Pt(4)


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])  # blank
    set_slide_bg(slide, BG)
    add_title(slide)
    add_sections(slide)
    add_footer(slide)
    prs.save(OUT)
    print(f"Saved: {OUT}")


if __name__ == "__main__":
    main()
