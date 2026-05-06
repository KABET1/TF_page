# -*- coding: utf-8 -*-
"""
Generates a new TF_BETC_AI_Report with code-snippet images embedded
inside the existing v7 report. Uses Pygments + PIL to render code as PNG
with a luxury dark gold theme, then inserts them at relevant section
boundaries inside the .docx via python-docx.
"""

import os
import io
from copy import deepcopy
from pathlib import Path

from pygments import highlight
from pygments.lexers import PythonLexer, JavascriptLexer, HtmlLexer
from pygments.formatters import ImageFormatter
from pygments.style import Style
from pygments.token import (
    Keyword, Name, Comment, String, Error, Number, Operator,
    Generic, Punctuation, Text, Whitespace
)
from PIL import Image, ImageDraw, ImageFont

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


# --------- Paths ---------
ROOT       = Path("/sessions/peaceful-affectionate-edison/mnt/مشروع كامل")
TF         = ROOT / "TF"
SRC_DOCX   = ROOT / "TF_BETC_AI_Report_v7.docx"
OUT_DIR    = Path("/sessions/peaceful-affectionate-edison/mnt/outputs")
IMG_DIR    = OUT_DIR / "code_images"
OUT_DOCX_T = OUT_DIR / "TF_BETC_AI_Report_v7.docx"   # copy of original we modify
OUT_DOCX_F = OUT_DIR / "TF_BETC_AI_Report_v8_with_code.docx"
IMG_DIR.mkdir(parents=True, exist_ok=True)


# --------- Pygments custom dark-gold style ---------
class GoldDarkStyle(Style):
    background_color = "#0d0d0d"
    highlight_color  = "#2a2410"
    styles = {
        Whitespace:                "#3a3a3a",
        Text:                      "#f5e9c8",
        Error:                     "#f87171",
        Comment:                   "italic #8a7d52",
        Comment.Preproc:           "#daa520",
        Keyword:                   "bold #ffd700",
        Keyword.Constant:          "bold #ffea70",
        Keyword.Namespace:         "bold #ffd700",
        Operator:                  "#ffd700",
        Operator.Word:             "bold #ffd700",
        Punctuation:               "#e0c870",
        Name:                      "#f5e9c8",
        Name.Builtin:              "#ffea70",
        Name.Function:             "bold #ffea70",
        Name.Class:                "bold #ffd700",
        Name.Decorator:            "#daa520",
        Name.Attribute:            "#ffe566",
        Name.Tag:                  "bold #ffd700",
        Number:                    "#ffe566",
        String:                    "#fde68a",
        String.Doc:                "italic #8a7d52",
        Generic.Heading:           "bold #ffd700",
        Generic.Subheading:        "bold #daa520",
        Generic.Inserted:          "#34d399",
        Generic.Deleted:           "#f87171",
    }


def render_code_to_png(code: str, language: str, out_path: Path,
                       title: str = "code") -> None:
    """Render code with pygments + add a title bar (gold/black look)."""
    lexer = {
        "python":     PythonLexer(),
        "javascript": JavascriptLexer(),
        "html":       HtmlLexer(),
    }[language]

    font = "DejaVu Sans Mono"
    formatter = ImageFormatter(
        style=GoldDarkStyle,
        font_name=font,
        font_size=15,
        line_numbers=True,
        line_number_bg="#141414",
        line_number_fg="#8a7d52",
        line_number_chars=3,
        line_pad=4,
        image_pad=18,
        line_number_pad=10,
    )

    raw_png = highlight(code, lexer, formatter)
    base    = Image.open(io.BytesIO(raw_png)).convert("RGB")

    # ---------- Build a title bar + frame ----------
    bar_h    = 44
    pad      = 0
    new_w    = base.width
    new_h    = base.height + bar_h
    canvas   = Image.new("RGB", (new_w, new_h), color="#0d0d0d")
    canvas.paste(base, (0, bar_h))

    draw = ImageDraw.Draw(canvas)
    # Header band gradient (manual, top → bottom of bar_h)
    for y in range(bar_h):
        ratio = y / bar_h
        r = int(20 + ratio * 5)
        g = int(20 + ratio * 5)
        b = int(20 + ratio * 5)
        draw.line([(0, y), (new_w, y)], fill=(r, g, b))

    # Three "window" dots
    cy = bar_h // 2
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = 16 + i * 22
        draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=color)

    # Title text (uses default truetype if available)
    try:
        title_font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVu"
                                        "Sans-Bold.ttf", 16)
    except Exception:
        title_font = ImageFont.load_default()

    draw.text((90, cy - 11), title, fill="#ffd700", font=title_font)

    # Bottom thin gold accent line
    draw.rectangle([(0, bar_h - 1), (new_w, bar_h)], fill="#ffd700")

    # Outer 1-px gold border
    draw.rectangle([(0, 0), (new_w - 1, new_h - 1)], outline="#3a2f10", width=1)

    canvas.save(out_path, format="PNG", optimize=True)


# --------- Helpers to read snippets ---------
def read_lines(path: Path, start: int, end: int) -> str:
    """Read a 1-indexed inclusive line range from a file (utf-8 tolerant)."""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()
    return "".join(lines[start - 1:end])


def read_first_def(path: Path, name: str, max_lines: int = 40) -> str:
    """Return the first `def NAME(...)` block (rough)."""
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    out, started, indent = [], False, None
    for ln in text:
        if not started:
            if (f"def {name}(" in ln) or (f"def {name} (" in ln):
                started = True
                indent  = len(ln) - len(ln.lstrip())
                out.append(ln)
        else:
            if ln.strip() == "" and len(out) < max_lines:
                out.append(ln); continue
            cur_indent = len(ln) - len(ln.lstrip())
            if ln.strip() and cur_indent <= indent:
                break
            out.append(ln)
            if len(out) >= max_lines:
                break
    return "\n".join(out)


# --------- Define the snippets we want ---------
SNIPPETS = []

# 1) Python — Flask API entry-point (api.py)
SNIPPETS.append({
    "title":    "api.py — نقطة دخول الخادم المحلي (Flask + Groq)",
    "lang":     "python",
    "filename": "01_api_flask.png",
    "code_fn":  lambda: read_lines(TF / "ai-model" / "api.py", 1, 60),
    "anchor":   "Groq API مع Llama",   # paragraph 78 region
    "caption":  "شكل 1  نقطة دخول الخادم المحلي api.py",
})

# 2) Python — feedback_engine.py
SNIPPETS.append({
    "title":    "feedback_engine.py — توليد التغذية الراجعة بخمسة مستويات",
    "lang":     "python",
    "filename": "02_feedback_engine.png",
    "code_fn":  lambda: read_lines(TF / "ai-model" / "feedback_engine.py", 1, 55),
    "anchor":   "FeedbackEngine",       # paragraph 96 region
    "caption":  "شكل 2  محرك التغذية الراجعة feedback_engine.py",
})

# 3) Python — rubric_scorer.py
SNIPPETS.append({
    "title":    "rubric_scorer.py — التحليل الدلالي و RubricParser",
    "lang":     "python",
    "filename": "03_rubric_scorer.png",
    "code_fn":  lambda: read_lines(TF / "ai-model" / "rubric_scorer.py", 1, 55),
    "anchor":   "RubricParser",         # paragraph 94 region
    "caption":  "شكل 3  محلل دليل المواصفات rubric_scorer.py",
})

# 4) JS — i18n.js (translation system)
SNIPPETS.append({
    "title":    "i18n.js — نظام اللغة الثنائي العربي/الإنجليزي",
    "lang":     "javascript",
    "filename": "04_i18n.png",
    "code_fn":  lambda: read_lines(TF / "js" / "i18n.js", 1, 55),
    "anchor":   "نظام اللغة",            # paragraph 87 region
    "caption":  "شكل 4  نظام اللغة الثنائي i18n.js",
})

# 5) JS — auth.js (firebase login flow)
SNIPPETS.append({
    "title":    "auth.js — مصادقة المدرس عبر Firebase",
    "lang":     "javascript",
    "filename": "05_auth.png",
    "code_fn":  lambda: read_lines(TF / "js" / "auth.js", 1, 55),
    "anchor":   "Firebase",             # paragraph 101 region
    "caption":  "شكل 5  نظام المصادقة auth.js",
})

# 6) JS — students.js
SNIPPETS.append({
    "title":    "students.js — إدارة الطلاب وعرض البطاقات",
    "lang":     "javascript",
    "filename": "06_students.png",
    "code_fn":  lambda: read_lines(TF / "js" / "students.js", 1, 50),
    "anchor":   "صفحة الطلاب",           # paragraph 61 region
    "caption":  "شكل 6  إدارة الطلاب students.js",
})

# 7) JS — grades.js
SNIPPETS.append({
    "title":    "grades.js — جدول العلامات وشرائط التقدم",
    "lang":     "javascript",
    "filename": "07_grades.png",
    "code_fn":  lambda: read_lines(TF / "js" / "grades.js", 1, 50),
    "anchor":   "صفحة العلامات",         # paragraph 63 region
    "caption":  "شكل 7  سجل العلامات grades.js",
})

# 8) HTML — index.html
SNIPPETS.append({
    "title":    "index.html — هيكل الصفحة الرئيسية",
    "lang":     "html",
    "filename": "08_index_html.png",
    "code_fn":  lambda: read_lines(TF / "index.html", 1, 60),
    "anchor":   "index.html",           # paragraph 57 region
    "caption":  "شكل 8  هيكل الصفحة الرئيسية index.html",
})

# 9) HTML — login.html
SNIPPETS.append({
    "title":    "login.html — صفحة تسجيل دخول المدرس",
    "lang":     "html",
    "filename": "09_login_html.png",
    "code_fn":  lambda: read_lines(TF / "login.html", 1, 60),
    "anchor":   "login.html",           # paragraph 59 region
    "caption":  "شكل 9  صفحة تسجيل الدخول login.html",
})

# 10) HTML — ai-assistant.html (top of head + opening body)
SNIPPETS.append({
    "title":    "ai-assistant.html — صفحة المساعد الذكي",
    "lang":     "html",
    "filename": "10_ai_assistant_html.png",
    "code_fn":  lambda: read_lines(TF / "ai-assistant.html", 1, 60),
    "anchor":   "ai-assistant.html",    # paragraph 65 region
    "caption":  "شكل 10  صفحة المساعد الذكي ai-assistant.html",
})


# --------- Render all snippets ---------
print("=== Rendering code images ===")
for s in SNIPPETS:
    code = s["code_fn"]()
    out  = IMG_DIR / s["filename"]
    render_code_to_png(code, s["lang"], out, title=s["title"])
    print(f"  ✓ {out.name}  ({out.stat().st_size//1024} KB)")


# --------- Insert into the docx ---------
print("\n=== Inserting code images into the docx ===")

doc = Document(SRC_DOCX)

def make_image_paragraph_after(anchor_para, image_path: Path,
                                caption_text: str, width_in: float = 6.2):
    """
    Insert an image + caption AFTER the given paragraph element (in document order).
    Uses python-docx's runs to add the picture, then re-orders the XML.
    """
    body = anchor_para._element.getparent()
    # 1) image paragraph
    img_p = doc.add_paragraph()
    img_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = img_p.add_run()
    run.add_picture(str(image_path), width=Inches(width_in))
    img_el = img_p._element

    # 2) caption paragraph
    cap_p = doc.add_paragraph()
    cap_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap_run = cap_p.add_run(caption_text)
    cap_run.bold = True
    cap_run.font.size = Pt(10)
    cap_run.font.color.rgb = RGBColor(0xB8, 0x86, 0x0B)  # dark gold
    cap_el = cap_p._element

    # 3) move them: insert AFTER anchor_para in document order
    # python-docx appended them at the end; remove + re-insert.
    body.remove(img_el)
    body.remove(cap_el)
    anchor_idx = list(body).index(anchor_para._element)
    body.insert(anchor_idx + 1, img_el)
    body.insert(anchor_idx + 2, cap_el)


def find_anchor(text_substr: str):
    """Find the first paragraph whose text contains the substring. Returns the paragraph or None."""
    for p in doc.paragraphs:
        if text_substr in p.text:
            return p
    return None


# Insert each snippet after its anchor paragraph
for s in SNIPPETS:
    anchor = find_anchor(s["anchor"])
    if anchor is None:
        print(f"  ! anchor not found for: {s['anchor']}")
        continue
    img_path = IMG_DIR / s["filename"]
    make_image_paragraph_after(anchor, img_path, s["caption"], width_in=6.2)
    print(f"  ✓ inserted {s['filename']} after «{s['anchor']}»")

# Add a final dedicated section: Appendix of code samples (already inserted above,
# but also append a small heading at the very end so the report ends gracefully).
doc.add_paragraph()
heading = doc.add_paragraph()
heading.alignment = WD_ALIGN_PARAGRAPH.RIGHT
hr = heading.add_run("ملحق  لقطات من الكود البرمجي")
hr.bold = True
hr.font.size = Pt(14)
hr.font.color.rgb = RGBColor(0xB8, 0x86, 0x0B)

note = doc.add_paragraph()
note.alignment = WD_ALIGN_PARAGRAPH.RIGHT
nr = note.add_run(
    "أُدرجت لقطات الكود الفعلية للنظام داخل الفصول السابقة عند ذكر كل مكوّن "
    "(Python للخادم  JavaScript للواجهة  HTML للصفحات) بثيم ذهبي أسود متناسق "
    "مع تصميم المنصة."
)
nr.font.size = Pt(11)

doc.save(OUT_DOCX_F)
print(f"\n✅ Saved: {OUT_DOCX_F}")
print(f"   Size : {OUT_DOCX_F.stat().st_size // 1024} KB")
