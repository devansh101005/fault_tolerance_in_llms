"""
build_midsem_deck.py -- builds the mid-semester review deck (12 Oct 2026) as an editable PowerPoint.

Style: one message per slide written as a sentence headline (assertion-evidence), diagrams
drawn as normal PowerPoint shapes (editable), paper slides as "cards" with full citation.
Every number comes from results/ in this repo or from the cited paper (section given).

USAGE
    python slides/build_midsem_deck.py          # -> slides/CSD493_MidSem_12Oct.pptx
"""

import os
import re

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

NAVY, BLUE, LBLUE = "1F2A44", "2F5B8F", "DBE8F7"
GRAY, LGRAY, MGRAY = "555555", "F1F2F4", "C9CED6"
RED, ORANGE, LORANGE, INK = "C0392B", "C4622D", "FBE3D6", "222222"
WHITE = "FFFFFF"
TOTAL = 31
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D, A, B = "Devansh Pandey", "Anamika Pal", "Abhinav Bachchas"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def rgb(h):
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- text helpers

def runs(par, text, size, color=INK, bold=False, italic=False):
    """Add text to a paragraph; **bold** segments are bold."""
    for i, part in enumerate(re.split(r"\*\*", text)):
        if not part:
            continue
        r = par.add_run()
        r.text = part
        r.font.size, r.font.name = Pt(size), "Calibri"
        r.font.bold = bold or (i % 2 == 1)
        r.font.italic = italic
        r.font.color.rgb = rgb(color)


def text(slide, x, y, w, h, lines, size=16, color=INK, bold=False, italic=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=4, bullet=False):
    """Text box. lines: list of strings; a line starting with '- ' is a bullet (if bullet=True all are)."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.04)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    for i, line in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        is_b = bullet or line.startswith("- ")
        if line.startswith("- "):
            line = line[2:]
        runs(p, ("•  " if is_b else "") + line, size, color, bold, italic)
    return tb


def box(slide, x, y, w, h, lines, fill=WHITE, line=NAVY, size=14, color=INK, dashed=False,
        bold_first=True, align=PP_ALIGN.CENTER, width=1.25, shape=MSO_SHAPE.RECTANGLE,
        anchor=MSO_ANCHOR.MIDDLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    s.shadow.inherit = False
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    s.line.color.rgb = rgb(line)
    s.line.width = Pt(width)
    if dashed:
        s.line.dash_style = 4  # dash
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.06)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    for i, ln in enumerate(lines if isinstance(lines, list) else [lines]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        runs(p, ln, size if i else size, color, bold=(bold_first and i == 0 and len(lines) > 1))
    return s


def arrow(slide, x1, y1, x2, y2, color=NAVY, width=1.5, dashed=False, head=True):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    if dashed:
        c.line.dash_style = 4
    if head:
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
    return c


def table(slide, x, y, w, rows, col_w, size=13, header=True, row_h=0.36, bold_col0=False):
    nr, nc = len(rows), len(rows[0])
    gf = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(row_h * nr))
    tbl = gf.table
    # plain grid style instead of the default coloured style
    tbl._tbl.tblPr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId").text = \
        "{5940675A-B579-460E-94D1-54222C63F5DA}"
    for j, cw in enumerate(col_w):
        tbl.columns[j].width = Inches(cw)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.07)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            head = header and i == 0
            cell.fill.fore_color.rgb = rgb(NAVY if head else WHITE)
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            runs(p, val, size, WHITE if head else INK, bold=head or (bold_col0 and j == 0))
    return tbl


def picture(slide, path, x, y, w=None, h=None):
    kw = {}
    if w:
        kw["width"] = Inches(w)
    if h:
        kw["height"] = Inches(h)
    return slide.shapes.add_picture(os.path.join(ROOT, path), Inches(x), Inches(y), **kw)


# ---------------------------------------------------------------- slide frame

def new_slide(n, headline, presenter, kicker=None, notes=None, head_size=26):
    s = prs.slides.add_slide(BLANK)
    n = len(prs.slides)  # numbered by position, so inserting a slide renumbers the rest
    top = 0.32
    if kicker:
        text(s, 0.55, 0.22, 12.2, 0.3, kicker, size=12, color=BLUE, bold=True)
        top = 0.5
    text(s, 0.55, top, 12.25, 1.0, headline, size=head_size, color=NAVY, bold=True,
         anchor=MSO_ANCHOR.TOP)
    rule = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.55), Inches(1.5), Inches(12.78), Inches(1.5))
    rule.line.color.rgb = rgb(MGRAY)
    rule.line.width = Pt(1)
    text(s, 0.55, 7.08, 9, 0.3, "CSD493 Mid-Semester Review", size=10, color="888888")
    text(s, 11.3, 7.08, 1.48, 0.3, f"{n} / {TOTAL}", size=10, color="888888", align=PP_ALIGN.RIGHT)
    if notes:
        s.notes_slide.notes_text_frame.text = notes
    return s


def takeaway(slide, y, label, body, size=15):
    """Plain conclusion line: thin rule above, bold label, no coloured box."""
    r = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.55), Inches(y), Inches(12.78), Inches(y))
    r.line.color.rgb = rgb(NAVY)
    r.line.width = Pt(0.75)
    text(slide, 0.55, y + 0.07, 12.25, 0.6, f"**{label}** {body}", size=size)


def source(slide, y, txt):
    text(slide, 0.55, y, 12.25, 0.3, txt, size=10.5, color="777777", italic=True)


# ================================================================ 1. title
s = prs.slides.add_slide(BLANK)
bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.28), prs.slide_height)
bar.fill.solid(); bar.fill.fore_color.rgb = rgb(NAVY); bar.line.fill.background()
text(s, 1.0, 1.55, 11.5, 0.9, "Fault Tolerance in Distributed LLM Serving", size=40, color=NAVY, bold=True)
text(s, 1.0, 2.45, 11.5, 0.6, "Keeping LLM requests alive when GPUs and machines fail: three papers, an open gap, and first results",
     size=20, color=GRAY)
ln_ = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(1.0), Inches(3.42), Inches(5.2), Inches(3.42))
ln_.line.color.rgb = rgb(BLUE); ln_.line.width = Pt(1.5)
text(s, 1.0, 3.7, 6, 1.4, ["Devansh Pandey (2310110461)", "Anamika Pal (2310110037)", "Abhinav Bachchas (2310110383)"],
     size=18, space=6)
text(s, 7.2, 3.7, 5.5, 1.6, ["Advisor: Dr. Archit Somani", "CSD493 Project-1, Monsoon 2026",
                              "Department of CSE, Shiv Nadar University", "Mid-semester review, 12 October 2026"],
     size=16, color=GRAY, space=6)
s.notes_slide.notes_text_frame.text = "Devansh: introduce the team and the topic in one sentence."

# ================================================================ 2. flow + message
s = new_slide(2, "Existing systems back up the KV cache, but none survives a whole-machine crash while balancing load, "
                 "or uses the free copy that split serving makes", D, kicker="OVERVIEW",
              notes="Say the main message slowly. Then walk the flow left to right and say who presents what.")
parts = [("Background", "why this field, how serving works, where the KV cache lives", A, "3-6"),
         ("Related work", "10 papers, how the 3 connect", D, "7-8"),
         ("Paper 1: DéjàVu", "ICML 2024", B, "9-12"),
         ("Paper 2: GhostServe", "MLSys 2026", A, "13-16"),
         ("Paper 3: LUMEN", "base paper, arXiv 2026", D, "17-21"),
         ("Gap, idea, results, plan", "comparison, open gap, our idea, first results", D, "22-30")]
for i, (t, sub, who, sl) in enumerate(parts):
    x = 0.55 + i * 2.07
    box(s, x, 2.15, 1.9, 1.55, [t, sub], fill=LBLUE if "Paper" in t else WHITE, line=NAVY, size=13)
    if i < 5:
        arrow(s, x + 1.9, 2.92, x + 2.07, 2.92)
text(s, 0.55, 4.2, 12.2, 1.6,
     ["- **KV cache**: the working memory of one request on the GPU. A crash wipes it and the request starts over.",
      "- **Backup**: a copy of that KV cache kept somewhere else, so the request can resume instead of restarting.",
      "- **The question**: where should the copy live so that it survives the failures that really happen?"], size=17)

# ================================================================ 3. problem statement
s = new_slide(3, "Problem: when a GPU or a whole machine crashes, every in-flight request loses its KV cache and must start again", D,
              kicker="PROBLEM STATEMENT",
              notes="Read the problem statement slowly. Then the three questions. Point at the diagram: backup on the same machine, "
                    "one crash loses both. End with the scope: crash failures, serving, split serving included.")
text(s, 0.55, 1.8, 6.0, 0.35, "Problem statement", size=16, color=NAVY, bold=True)
text(s, 0.55, 2.2, 6.0, 1.4,
     "Keep a copy of each request's KV cache that survives both GPU and whole-machine crashes, without overloading the "
     "surviving workers, also in split prefill/decode serving.", size=17)
text(s, 0.55, 3.6, 6.0, 0.35, "Three questions", size=16, color=NAVY, bold=True)
qs = [("1. What to copy?", "full KV cache, coded parity, or a copy that already exists"),
      ("2. Where to put the copy?", "another worker, another machine, chosen by load"),
      ("3. How to recover?", "restore instead of recompute, without overloading survivors")]
for i, (q, d) in enumerate(qs):
    box(s, 0.55, 4.05 + i * 0.78, 6.0, 0.68, [f"**{q}**  {d}"], fill=WHITE, line=MGRAY, size=14,
        bold_first=False, align=PP_ALIGN.LEFT)
box(s, 7.0, 1.85, 2.75, 1.85, [""], fill=WHITE, line=RED, dashed=True)
text(s, 7.1, 1.9, 2.6, 0.3, "Machine A (crashes)", size=12, color=RED, bold=True)
box(s, 7.15, 2.35, 1.15, 1.1, ["W1", "request r"], fill=LBLUE, line=BLUE, size=12)
box(s, 8.45, 2.35, 1.15, 1.1, ["W2", "backup of r"], fill=LORANGE, line=ORANGE, size=12)
box(s, 10.05, 1.85, 2.73, 1.85, [""], fill=WHITE, line=MGRAY, dashed=True)
text(s, 10.15, 1.9, 2.5, 0.3, "Machine B", size=12, color=GRAY, bold=True)
box(s, 10.2, 2.35, 1.15, 1.1, ["W3"], fill=LBLUE, line=BLUE, size=12)
box(s, 11.5, 2.35, 1.15, 1.1, ["W4"], fill=LBLUE, line=BLUE, size=12)
text(s, 7.0, 3.8, 5.78, 0.6, "If the backup sits on the same machine, one crash loses the request and its backup together.",
     size=13, color=GRAY, italic=True)
text(s, 7.0, 4.5, 5.78, 0.35, "Scope", size=16, color=NAVY, bold=True)
text(s, 7.0, 4.9, 5.78, 1.9,
     ["- **Failures:** GPU (worker) and whole-machine crashes; crash faults, not Byzantine.",
      "- **Setting:** LLM serving (not training), including split prefill/decode.",
      "- **Success:** fewer requests lose their backup, faster recovery, no slowdown when nothing fails."],
     size=14, space=6)

# ================================================================ 3. why this field
s = new_slide(3, "LLM serving is a distributed system, and one crashed worker slows down every user, not only its own", A, kicker="MOTIVATION",
              notes="Two numbers from LUMEN's simulation: 4x longer wait, although only 2.7% of requests were on the dead worker. "
                    "Point: survivors get overloaded. Then: restarting a serving instance can take minutes.")
text(s, 0.55, 1.8, 7.3, 4.4,
     ["- A service runs many copies of a model (**workers**) on many GPUs and servers; a router spreads the requests.",
      "- Each request keeps state on its GPU (the **KV cache**). A crash wipes the state of every request on that worker.",
      "- The survivors must absorb the lost work, so **everyone** waits longer.",
      "- Bringing a failed instance back can take **up to 10 minutes** (re-initialise, reload the weights).",
      "- **Why we chose it:** the fixes are classic distributed systems (replication, placement across failure domains, recovery without overload), which matches our coursework, and the newest papers still leave clear gaps."],
     size=17, space=10)
box(s, 8.4, 1.85, 4.35, 1.45, ["4.0×", "longer wait for the first token when 1 of 4 workers failed"], fill=WHITE, line=MGRAY, size=15)
s.shapes[-1].text_frame.paragraphs[0].runs[0].font.size = Pt(36)
box(s, 8.4, 3.45, 4.35, 1.45, ["2.7%", "of requests were actually on the failed worker"], fill=WHITE, line=MGRAY, size=15)
s.shapes[-1].text_frame.paragraphs[0].runs[0].font.size = Pt(36)
text(s, 8.4, 5.0, 4.35, 0.9, "LUMEN §3.1, simulated 4-worker cluster, Llama-3-70B. The 10-minute figure: KevlarFlow, citing Jaiswal et al. 2025.",
     size=11, color="777777", italic=True)

# ================================================================ 4. prefill / decode / KV
s = new_slide(4, "A request has two phases; the KV cache built in them is the per-request state that a crash destroys", A, kicker="BACKGROUND",
              notes="Prefill reads the whole prompt once and creates the KV cache. Decode adds one entry per new token. "
                    "Map to DS: worker = stateful replica, KV cache = session state. Losing it = replay the session.")
box(s, 0.55, 1.95, 1.2, 0.95, ["Prompt"], fill=LGRAY, line=MGRAY, size=15)
box(s, 2.05, 1.95, 2.05, 0.95, ["Prefill", "reads the whole prompt once"], fill=LBLUE, line=BLUE, size=13)
box(s, 4.4, 1.95, 2.05, 0.95, ["Decode", "one new token per step"], fill=LBLUE, line=BLUE, size=13)
box(s, 6.75, 1.95, 1.0, 0.95, ["Answer"], fill=LGRAY, line=MGRAY, size=15)
arrow(s, 1.75, 2.42, 2.05, 2.42); arrow(s, 4.1, 2.42, 4.4, 2.42); arrow(s, 6.45, 2.42, 6.75, 2.42)
box(s, 2.05, 3.35, 4.4, 0.85, ["KV cache of this request (in GPU memory)",
                               "Keys and Values of the prompt, plus one entry per generated token"],
    fill=LORANGE, line=ORANGE, size=12)
arrow(s, 3.07, 2.9, 3.07, 3.35, color=ORANGE); arrow(s, 5.42, 2.9, 5.42, 3.35, color=ORANGE)
text(s, 0.55, 4.45, 7.2, 1.9,
     ["- Size grows with every token. Qwen2.5-1.5B: **28 KB per token**, so a 16K-token prompt is about **470 MB**.",
      "- A crash frees that GPU memory: the request must run its prefill again from the prompt."],
     size=15, space=8)
table(s, 8.1, 1.95, 4.68,
      [["LLM serving", "Distributed-systems view"],
       ["Worker (one model copy)", "Stateful server / replica"],
       ["KV cache", "Per-request session state"],
       ["Prefill, then decode", "Costly setup, then a long loop"],
       ["KV cache lost", "Session lost: replay it all"],
       ["Backup of the KV cache", "Backup replica of the state"]],
      [2.2, 2.48], size=13, row_h=0.5)
source(s, 6.65, "28 KB/token = 2 (K,V) × 28 layers × 2 KV heads × 128 dims × 2 bytes, from the model's config file.")

# ================================================================ 5. block table
s = new_slide(5, "vLLM stores the KV cache in fixed 16-token blocks; a per-request block table maps them, like OS paging", A, kicker="BACKGROUND  ·  WHERE THE KV CACHE IS STORED",
              notes="Answer to sir's question 'in which data structure is the KV cache stored'. Blocks in a GPU pool, block table "
                    "logical->physical, free list. Blocks of one request need not be next to each other.")
text(s, 0.75, 1.75, 2.6, 0.35, "Block table (request A)", size=14, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
table(s, 0.75, 2.15, 2.6, [["logical", "physical"], ["0", "#4"], ["1", "#0"], ["2", "#12"]], [1.3, 1.3],
      size=14, row_h=0.42)
x0, y0, bw, bh, g = 4.4, 2.15, 1.42, 0.78, 0.12
text(s, x0, 1.75, 4 * bw + 3 * g, 0.35, "GPU memory: pool of KV blocks", size=14, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
used = {0: ("A1", LBLUE, BLUE), 4: ("A0", LBLUE, BLUE), 12: ("A2", LBLUE, BLUE), 6: ("B0", LORANGE, ORANGE), 9: ("B1", LORANGE, ORANGE)}
for i in range(16):
    bx, by = x0 + (i % 4) * (bw + g), y0 + (i // 4) * (bh + g)
    lab, f, l = used.get(i, ("", LGRAY, MGRAY))
    box(s, bx, by, bw, bh, [lab] if lab else [""], fill=f, line=l, size=17, color=NAVY)
    if lab:
        s.shapes[-1].text_frame.paragraphs[0].runs[0].font.bold = True
    text(s, bx + 0.03, by + 0.02, 0.6, 0.25, f"#{i}", size=10, color="777777")
cy = lambda r: y0 + r * (bh + g) + bh / 2
arrow(s, 3.35, 2.78, x0, cy(1)); arrow(s, 3.35, 3.2, x0, cy(0)); arrow(s, 3.35, 3.62, x0, cy(3))
for k, (lab, f, l) in enumerate([("request A", LBLUE, BLUE), ("request B", LORANGE, ORANGE), ("free (on the free list)", LGRAY, MGRAY)]):
    box(s, 0.85, 4.25 + k * 0.38, 0.22, 0.22, [""], fill=f, line=l)
    text(s, 1.15, 4.2 + k * 0.38, 2.4, 0.3, lab, size=12)
text(s, 10.6, 2.15, 2.2, 3.4,
     ["Each block: Keys and Values of 16 tokens.",
      "New blocks come from a free list as the answer grows.",
      "Blocks need not be contiguous: no fragmentation."], size=13, color=GRAY, space=10)
takeaway(s, 5.85, "Why it matters:", "before vLLM, systems used only 20.4–38.2% of KV memory for real tokens; vLLM reaches near-zero waste. "
         "A backup is a copy of these blocks somewhere else; in our lab, re-sending a 512-token prompt reused 496 tokens (31 full blocks).", size=14)
source(s, 6.75, "Kwon et al., \"Efficient Memory Management for LLM Serving with PagedAttention\", SOSP 2023 (default block size 16).")

# ================================================================ 6. split serving
s = new_slide(6, "Split (disaggregated) serving runs prefill and decode on different GPUs and copies the KV cache between them", A, kicker="BACKGROUND",
              notes="DistServe's idea. Right after the transfer the KV cache exists on two machines. Our main idea uses exactly this.")
box(s, 0.9, 2.0, 4.6, 2.3, [""], fill=WHITE, line=MGRAY, dashed=True)
text(s, 1.0, 2.05, 3, 0.3, "Machine 1", size=12, color=GRAY)
box(s, 1.5, 2.55, 3.4, 1.35, ["Prefill GPU", "reads the prompt, builds the KV cache"], fill=LBLUE, line=BLUE, size=14)
box(s, 7.8, 2.0, 4.6, 2.3, [""], fill=WHITE, line=MGRAY, dashed=True)
text(s, 7.9, 2.05, 3, 0.3, "Machine 2", size=12, color=GRAY)
box(s, 8.4, 2.55, 3.4, 1.35, ["Decode GPU", "writes the answer token by token"], fill=LBLUE, line=BLUE, size=14)
arrow(s, 4.9, 3.22, 8.4, 3.22, color=ORANGE, width=2.5)
text(s, 5.2, 2.75, 2.9, 0.4, "KV cache copied once", size=14, color=ORANGE, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.9, 4.7, 11.5, 1.6,
     ["- Why: a long prefill no longer blocks other users' decoding, so both phases can be tuned separately.",
      "- Introduced by DistServe (OSDI 2024); also Splitwise (ISCA 2024) and Mooncake (FAST 2025); supported in vLLM through KV connectors.",
      "- **Important for us:** right after the copy, the same KV cache exists on two machines."], size=16, space=8)
source(s, 6.75, "Zhong et al., \"DistServe: Disaggregating Prefill and Decoding for Goodput-optimized LLM Serving\", OSDI 2024.")

# ================================================================ 7. related work table
s = new_slide(7, "We found ten relevant papers in three groups: serving engines, split serving, and fault tolerance", D, kicker="RELATED WORK",
              notes="Read only the group names and the three bold papers. Say we read DejaVu, GhostServe and LUMEN in depth, "
                    "KevlarFlow's key sections, and the rest for background.")
rows = [["Paper", "Venue", "Group", "What it does", "We read"],
        ["vLLM / PagedAttention", "SOSP 2023", "Serving engine", "Paged KV cache with a block table", "Read"],
        ["Sarathi-Serve", "OSDI 2024", "Serving engine", "Chunked prefill so decode is not blocked", "Background"],
        ["DistServe", "OSDI 2024", "Split serving", "Prefill and decode on separate GPUs", "Read"],
        ["Splitwise", "ISCA 2024", "Split serving", "Phase splitting across machines", "Background"],
        ["Mooncake", "FAST 2025", "Split serving", "KV-cache-centric split architecture", "Background"],
        ["**DéjàVu**", "ICML 2024", "Fault tolerance", "Streams each worker's KV to the next worker", "In depth"],
        ["KevlarFlow", "arXiv, Jan 2026", "Fault tolerance", "Background KV replication to other nodes", "Key sections"],
        ["**GhostServe**", "MLSys 2026", "Fault tolerance", "Erasure-coded KV backup inside one server", "In depth"],
        ["**LUMEN** (base paper)", "arXiv, Jun 2026", "Fault tolerance", "Load-aware backup placement and recovery", "In depth"],
        ["KV-cache management survey", "arXiv, Jun 2026", "Survey", "Map of KV systems, incl. recovery", "Relevant parts"]]
table(s, 0.55, 1.75, 12.23, rows, [2.75, 1.65, 1.75, 4.48, 1.6], size=13, row_h=0.42)
source(s, 6.55, "All arXiv IDs checked on arXiv on 11 Oct 2026; full list on slide 31.")

# ================================================================ 8. how the papers connect
s = new_slide(8, "Each paper fixes the previous one's weakness, but none closes the last gap", D, kicker="RELATED WORK",
              notes="This is the story of the next 13 slides. DejaVu full copy fixed neighbour; GhostServe cheaper copy but one server; "
                    "LUMEN smart placement but ignores machines; our gap.")
chain = [("DéjàVu", "ICML 2024", "full copy of the KV cache, always to the next worker", WHITE, NAVY),
         ("GhostServe", "MLSys 2026", "much cheaper coded copy, but only inside one server", WHITE, NAVY),
         ("LUMEN", "arXiv 2026", "copy placed by load across workers, but blind to machines", LBLUE, BLUE),
         ("Our gap", "this project", "machine-aware + load-aware copies, and the free copy in split serving", WHITE, RED)]
for i, (t, v, d, f, l) in enumerate(chain):
    x = 0.55 + i * 3.15
    box(s, x, 2.0, 2.75, 2.1, [t, v, d], fill=f, line=l, size=14, dashed=(l == RED), width=1.5)
    if i < 3:
        arrow(s, x + 2.75, 3.05, x + 3.15, 3.05, width=2)
labels = ["copy is too expensive", "copy dies with the server", "copy can share a machine"]
for i, lab in enumerate(labels):
    text(s, 0.55 + i * 3.15 + 2.0, 4.25, 2.3, 0.6, "weakness: " + lab, size=12, color=GRAY, italic=True, align=PP_ALIGN.CENTER)
text(s, 0.55, 5.2, 12.2, 1.2,
     ["- Same question in all three: **what to copy, where to put the copy, and how to recover from it.**",
      "- We explain each paper as setting → problem → architecture → recovery → results → limits."], size=16, space=8)

# ================================================================ 9. DejaVu card
s = new_slide(9, "DéjàVu: KV-cache Streaming for Fast, Fault-tolerant Generative LLM Serving", B,
              kicker="RELATED WORK  ·  PAPER 1  ·  F. Strati, S. McAllister, A. Phanishayee, J. Tarnawski, A. Klimovic  ·  ETH Zurich, CMU, Microsoft Research  ·  ICML 2024",
              notes="Setting: pipeline parallelism, model cut by layers, one stage per server, each stage holds KV for its layers for all requests. "
                    "Three problems. Key idea: one fast KV-streaming library used three ways; we care about replication.", head_size=24)
text(s, 0.55, 1.75, 6, 0.35, "Setting: pipeline parallelism (one stage per server)", size=15, color=NAVY, bold=True)
for i in range(4):
    box(s, 0.55 + i * 1.55, 2.2, 1.35, 0.8, [f"Stage {i + 1}", "its layers + their KV"], fill=LBLUE, line=BLUE, size=12)
    if i < 3:
        arrow(s, 1.9 + i * 1.55, 2.6, 2.1 + i * 1.55, 2.6)
text(s, 0.55, 3.15, 6.0, 0.9, "Each stage keeps the KV cache of its own layers for every request in flight, so one failed stage damages every request.",
     size=14, color=GRAY)
text(s, 0.55, 4.15, 6.1, 0.35, "Three problems they found", size=15, color=NAVY, bold=True)
text(s, 0.55, 4.55, 6.1, 2.2,
     ["- **Pipeline bubbles:** prompt processing is 1.4–106× longer than one token step, so stages sit idle.",
      "- **Wasted GPU memory:** KV space is reserved for every microbatch at maximum length.",
      "- **Slow failure recovery:** a failure restarts every request (their example: 1.89× end-to-end latency)."],
     size=14, space=6)
box(s, 7.1, 1.8, 5.68, 4.6, [""], fill=WHITE, line=MGRAY)
text(s, 7.3, 1.9, 5.3, 0.35, "Key idea: one fast KV-streaming library, DéjàVuLib", size=15, color=NAVY, bold=True)
text(s, 7.3, 2.35, 5.3, 3.9,
     ["- **Prompt → token machines:** stream the prompt's KV cache to separate token-generation machines (fixes bubbles).",
      "- **GPU ↔ CPU swapping:** keep only the active microbatch's KV on the GPU (fixes memory waste).",
      "- **Replication:** every worker continuously copies its KV cache to the next worker's CPU memory (fixes failures).",
      "- Copies run in the background; gathering scattered KV pieces into one buffer first made copying **95×** faster."],
     size=14, space=9)
takeaway(s, 6.5, "For us:", "the replication use, a live backup of the KV cache on another machine, is the part that matters.", size=14)

# ================================================================ 10. DejaVu architecture
s = new_slide(10, "A central controller watches the workers; KV data goes worker to worker, each backing up to the next in a ring", B,
              kicker="RELATED WORK  ·  PAPER 1  ·  DÉJÀVU  ·  ARCHITECTURE",
              notes="Controller: heartbeats and progress (x, j, t). Each stage: GPU holds own KV, CPU holds replica of previous stage. "
                    "Orange arrows: replication to the next stage; last stage wraps to the first: a ring.")
box(s, 4.45, 1.75, 4.45, 0.8, ["Controller (central)", "collects heartbeats and backup progress (x, j, t)"], fill=LGRAY, line=NAVY, size=13)
sx = [0.75, 3.9, 7.05, 10.2]
for i, x in enumerate(sx):
    box(s, x, 3.15, 2.4, 0.85, [f"Stage {i + 1}: GPU", "its layers + own KV cache"], fill=LBLUE, line=BLUE, size=12)
    prev = 4 if i == 0 else i
    box(s, x, 4.0, 2.4, 0.7, [f"CPU: replica of stage {prev}"], fill=LGRAY, line=MGRAY, size=12)
    arrow(s, 6.67, 2.55, x + 1.2, 3.15, color=GRAY, width=1, dashed=True, head=False)
for i in range(3):
    arrow(s, sx[i] + 2.4, 3.55, sx[i + 1], 4.35, color=ORANGE, width=2)
# ring: stage 4 back to stage 1 along the bottom
arrow(s, sx[3] + 1.2, 4.7, sx[3] + 1.2, 5.0, color=ORANGE, width=2, head=False)
arrow(s, sx[3] + 1.2, 5.0, sx[0] + 1.2, 5.0, color=ORANGE, width=2, head=False)
arrow(s, sx[0] + 1.2, 5.0, sx[0] + 1.2, 4.7, color=ORANGE, width=2)
text(s, 4.5, 5.02, 4.4, 0.3, "replication ring: stage 4 → stage 1", size=12, color=ORANGE, align=PP_ALIGN.CENTER)
text(s, 0.55, 5.45, 12.2, 1.4,
     ["- Worker x receives KV updates from worker (x−1) mod N and reports (x, j, t) to the controller: “my copy of x−1 is complete up to microbatch j, step t”.",
      "- Workers send heartbeats; a worker that misses them for a set time is declared failed and serving stops.",
      "- In the paper's failure experiment every stage does both prompt and token work; separate prompt and token pipelines are an option."],
     size=14, space=6)

# ================================================================ 11. DejaVu recovery
s = new_slide(11, "On a failure, the backup is copied back and only the steps not yet replicated are re-executed", B,
              kicker="RELATED WORK  ·  PAPER 1  ·  DÉJÀVU  ·  RECOVERY",
              notes="Stage 3 loses its own KV and the replica it held for stage 2. (1) stage 4 sends back stage 3's KV, "
                    "(2) stage 2 re-sends its KV. Controller finds first (j,t) not yet replicated; everyone resumes there.")
for i, x in enumerate(sx):
    failed = i == 2
    box(s, x, 1.85, 2.4, 0.85, [f"Stage {i + 1}" + (" (failed)" if failed else ""), "LOST: own KV" if failed else "own KV cache"],
        fill=WHITE if failed else LBLUE, line=RED if failed else BLUE, dashed=failed, size=12)
    prev = 4 if i == 0 else i
    box(s, x, 2.7, 2.4, 0.7, [("LOST: " if failed else "") + f"replica of stage {prev}"],
        fill=WHITE if failed else LGRAY, line=RED if failed else MGRAY, dashed=failed, size=12)
arrow(s, sx[3], 3.05, sx[2] + 2.4, 2.25, color=BLUE, width=2.5)
text(s, 9.35, 2.12, 0.6, 0.4, "①", size=18, color=BLUE, bold=True)
arrow(s, sx[1] + 2.4, 2.25, sx[2], 3.05, color=ORANGE, width=2.5)
text(s, 6.4, 2.12, 0.6, 0.4, "②", size=18, color=ORANGE, bold=True)
text(s, 0.55, 3.75, 7.4, 3.0,
     ["1. **Detect:** the controller misses stage 3's heartbeats and stops serving.",
      "2. **① Restore:** stage 4 holds stage 3's backup and sends it back.",
      "3. **② Rebuild the ring:** stage 2 re-sends its own KV, so stage 3 again holds stage 2's backup.",
      "4. **Find the gap:** from the (x, j, t) reports, the controller finds the first microbatch j and step t not yet replicated.",
      "5. **Resume:** the controller sends (j, t) to all workers; stage 1 restarts from that step."], size=15, space=8)
box(s, 8.3, 3.8, 4.48, 2.6, ["In distributed-systems terms",
                             "Primary–backup with asynchronous log shipping to the successor on a ring. "
                             "Only the un-shipped tail of steps is lost and replayed. All stages replay because stage x needs stage x−1's output."],
    fill=WHITE, line=MGRAY, size=14, align=PP_ALIGN.LEFT)

# ================================================================ 12. DejaVu results
s = new_slide(12, "With one stage failure, latency rose 1.91× with restart but only 1.24× with DéjàVu", B,
              kicker="RELATED WORK  ·  PAPER 1  ·  DÉJÀVU  ·  RESULTS AND LIMITS",
              notes="Setup: OPT-66B, 4 machines, 4 pipeline stages, 500-token prompts, 1000 generated tokens, failure at step 1200 (5.2.3). "
                    "Streaming costs at most 2%. Throughput up to 1.88x/2x vs FasterTransformer is the bubble fix, not the failure fix.")
table(s, 0.55, 1.8, 6.6, [["Result", "Value"],
                          ["Latency after one failure (restart)", "1.91×"],
                          ["Latency after one failure (DéjàVu)", "1.24×"],
                          ["Slowdown from streaming, no failure", "≤ 2%"],
                          ["Throughput vs FasterTransformer", "up to 1.88× / 2×"]],
      [4.4, 2.2], size=14, row_h=0.48)
text(s, 0.55, 4.35, 6.6, 1.5,
     "Failure test (§5.2.3): OPT-66B on 4 machines, 4 pipeline stages, 500-token prompts, 1,000 generated tokens, failure at token step 1200. "
     "Throughput: OPT-66B / BLOOM-176B.", size=13, color=GRAY)
text(s, 7.6, 1.8, 5.2, 0.35, "What it leaves open", size=16, color=NAVY, bold=True)
text(s, 7.6, 2.25, 5.2, 4.0,
     ["- **Fixed neighbour:** the backup always goes to the next worker, whatever its load; all recovery work lands there (LUMEN's critique, §1).",
      "- **Blind to machines:** if x and x+1 share a server, one server crash loses the data and its backup (our observation).",
      "- **Full copy:** the backup is as large as the KV cache itself (GhostServe's critique).",
      "- **Narrow setting:** pipeline parallelism, built on FasterTransformer."], size=14, space=9)
source(s, 6.75, "Strati et al., ICML 2024 (arXiv 2403.01876), §5.2.3 and abstract.")

# ================================================================ 13. GhostServe card
s = new_slide(13, "GhostServe: A Lightweight Checkpointing System in the Shadow for Fault-Tolerant LLM Serving", A,
              kicker="RELATED WORK  ·  PAPER 2  ·  S. Jayakody, Y. Zhao, C. Nehate, J. Wang  ·  MLSys 2026 (Bellevue, WA)",
              notes="Setting: one server, tensor parallelism (TP=8 on 8xH200), long contexts, built on SGLang. Problem: full replication "
                    "costs too much host memory and I/O inside a node; recompute is slow.", head_size=24)
text(s, 0.55, 1.75, 6.0, 0.35, "Setting: one server, tensor parallelism", size=15, color=NAVY, bold=True)
box(s, 0.55, 2.2, 5.9, 2.1, [""], fill=WHITE, line=MGRAY, dashed=True)
text(s, 0.65, 2.25, 3, 0.3, "one server (8 GPUs, TP = 8)", size=12, color=GRAY)
for i in range(8):
    box(s, 0.75 + i * 0.7, 2.7, 0.6, 0.75, [f"GPU {i}"], fill=LBLUE, line=BLUE, size=10)
box(s, 0.75, 3.6, 5.5, 0.55, ["each GPU holds a slice of every request's KV cache"], fill=LGRAY, line=MGRAY, size=12)
text(s, 0.55, 4.5, 6.0, 2.0,
     ["- Long contexts (32K–64K tokens tested): a huge KV cache per request.",
      "- Built on SGLang; models LLaMA-3-8B/70B, GPT-OSS-20B/120B, DeepSeek-R1-32B."], size=14, space=6)
text(s, 7.0, 1.75, 5.8, 0.35, "Problem", size=15, color=NAVY, bold=True)
text(s, 7.0, 2.2, 5.8, 3.6,
     ["- **Recompute** after a failure is slow for long contexts.",
      "- **Full replication** (DéjàVu-style) costs large host memory and I/O; with tensor parallelism the copying cannot be hidden behind computation.",
      "- **Their question:** can we protect the KV cache without copying all of it?"], size=15, space=10)
takeaway(s, 6.35, "Key idea (next slide):", "store erasure-coded parity of the KV cache in host memory, not a full copy.", size=14)

# ================================================================ 14. GhostServe idea
s = new_slide(14, "GhostServe stores erasure-coded parity of the KV cache in host memory instead of a full copy", A,
              kicker="RELATED WORK  ·  PAPER 2  ·  GHOSTSERVE  ·  IDEA",
              notes="Like RAID: from the data shards compute parity; if one shard is lost, rebuild it from parity + survivors. "
                    "Paper Fig. 2: 75% less host memory, 73% lower checkpoint latency than replication.")
for i in range(4):
    box(s, 0.8 + i * 1.6, 2.0, 1.35, 0.95, [f"GPU {i}", f"KV shard D{i + 1}"], fill=LBLUE, line=BLUE, size=13)
    arrow(s, 1.47 + i * 1.6, 2.95, 3.85, 3.55, color=GRAY, width=1)
box(s, 2.95, 3.55, 1.8, 0.6, ["encode (e.g. XOR)"], fill=WHITE, line=NAVY, size=13)
arrow(s, 3.85, 4.15, 3.85, 4.55, width=1.5)
box(s, 2.6, 4.55, 2.5, 0.85, ["Host (CPU) memory", "parity shard P"], fill=LORANGE, line=ORANGE, size=13)
box(s, 7.6, 2.0, 1.6, 0.95, ["GPU 2 fails", "D3 lost"], fill=WHITE, line=RED, dashed=True, size=13)
arrow(s, 9.2, 2.47, 10.0, 2.47)
box(s, 10.0, 2.0, 2.75, 0.95, ["Rebuild D3", "from P + D1, D2, D4"], fill=LBLUE, line=BLUE, size=13)
text(s, 7.6, 3.35, 5.2, 2.2,
     ["- Same principle as RAID and erasure-coded storage: keep a little redundancy, not a full copy.",
      "- Parity is produced while serving continues (“in the shadow”)."], size=15, space=10)
takeaway(s, 5.85, "Measured in the paper (Fig. 2):", "compared with replication, 75% less host memory and 73% lower checkpointing latency.", size=15)
source(s, 6.75, "Illustration with 4 shards; GhostServe applies erasure coding to the KV shards of tensor-parallel GPUs.")

# ================================================================ 15. GhostServe recovery
s = new_slide(15, "Recovery recomputes the first part of the KV cache while rebuilding the rest from parity, at the same time", A,
              kicker="RELATED WORK  ·  PAPER 2  ·  GHOSTSERVE  ·  RECOVERY",
              notes="Hybrid recovery (Algorithm 1): compute how many units r to recompute; GPU recomputes those while parity shards "
                    "come from CPU and the rest is reconstructed. GPUs do not sit idle waiting for all parity.")
box(s, 0.55, 2.3, 1.7, 1.6, ["Failure detected", "lost KV units known"], fill=WHITE, line=RED, dashed=True, size=13)
arrow(s, 2.25, 2.75, 2.75, 2.45); arrow(s, 2.25, 3.45, 2.75, 3.75)
box(s, 2.75, 1.95, 5.4, 0.85, ["GPU: recompute the first r units of the lost KV"], fill=LBLUE, line=BLUE, size=14)
box(s, 2.75, 3.35, 5.4, 0.85, ["CPU → GPU: load parity, reconstruct the remaining units"], fill=LORANGE, line=ORANGE, size=14)
arrow(s, 8.15, 2.37, 8.75, 2.95); arrow(s, 8.15, 3.77, 8.75, 3.25)
box(s, 8.75, 2.55, 2.4, 1.1, ["Resume decoding"], fill=WHITE, line=NAVY, size=15)
text(s, 2.75, 2.85, 5.4, 0.4, "both lanes run in parallel", size=12, color=GRAY, italic=True, align=PP_ALIGN.CENTER)
text(s, 0.55, 4.6, 12.2, 1.8,
     ["- The number of recomputed units r is calculated from the request and system parameters (Algorithm 1), so GPUs do not sit idle waiting for all parity.",
      "- Example from the paper: LLaMA-3-70B with 64K input tokens recovers in **under 5 seconds**, versus **close to 2 minutes** for an SSD-based method."],
     size=15, space=10)
source(s, 6.75, "Jayakody et al., MLSys 2026 (arXiv 2605.00831), Algorithm 1 and evaluation.")

# ================================================================ 16. GhostServe results
s = new_slide(16, "GhostServe checkpoints up to 2.7× faster and recovers 2.1× faster, but only inside one server", A,
              kicker="RELATED WORK  ·  PAPER 2  ·  GHOSTSERVE  ·  RESULTS AND LIMITS",
              notes="Numbers are from the abstract. (The conclusion swaps 2.7 and 2.1; we quote the abstract.) Limits: one server, "
                    "parity in that server's host memory; cross-node is only a suggested extension; they call split-serving FT an open question.")
table(s, 0.55, 1.8, 6.4, [["Compared with existing methods", "Improvement"],
                          ["Checkpointing latency", "up to 2.7×"],
                          ["Recovery latency (single batch)", "2.1×"],
                          ["Median response latency with failures", "1.2×"]],
      [4.4, 2.0], size=14, row_h=0.5)
text(s, 0.55, 4.0, 6.4, 0.9, "Numbers as stated in the abstract.", size=12, color=GRAY, italic=True)
text(s, 7.4, 1.8, 5.4, 0.35, "What it leaves open", size=16, color=NAVY, bold=True)
text(s, 7.4, 2.25, 5.4, 3.6,
     ["- **One server:** designed for GPU (device) failures inside a node with tensor parallelism.",
      "- **Parity lives in the same server:** if the whole server crashes, the parity is gone too. Cross-node placement is only sketched as an extension.",
      "- **Decode-heavy workloads** still need investigation (§8).",
      "- **Split serving is open, in their words:**"], size=14, space=9)
text(s, 7.75, 4.85, 5.05, 1.3, "“how to provide fault tolerance for both prefill and decode workers remains an open question.”",
     size=15, color=NAVY, italic=True)
source(s, 6.75, "Jayakody et al., MLSys 2026 (arXiv 2605.00831), abstract and §8 (Discussion and Limitation).")

# ================================================================ 17. LUMEN card
s = new_slide(17, "LUMEN: Coordinated Failure Recovery for Distributed LLM Serving", D,
              kicker="RELATED WORK  ·  PAPER 3  ·  BASE PAPER  ·  Z. Cao, P. P. C. Lee et al.  ·  CUHK  ·  arXiv 2606.17787, June 2026 (preprint)",
              notes="Setting: many full model copies behind a gateway. Insight: a failure is a load problem. Replayed requests waited 24-29 s "
                    "in their simulation. Built on SGLang plus the Vidur simulator.", head_size=24)
text(s, 0.55, 1.75, 6.0, 0.35, "Setting", size=15, color=NAVY, bold=True)
box(s, 0.55, 2.2, 1.6, 0.8, ["Gateway"], fill=LGRAY, line=NAVY, size=14)
for i in range(4):
    box(s, 2.75 + i * 0.95, 2.2, 0.8, 0.8, [f"W{i + 1}"], fill=LBLUE, line=BLUE, size=13)
arrow(s, 2.15, 2.6, 2.75, 2.6)
text(s, 0.55, 3.15, 6.0, 1.0, "Many workers, each a full copy of the model, serving requests end to end (prefill + decode on the same worker).",
     size=14, color=GRAY)
text(s, 0.55, 4.25, 6.0, 0.35, "Key insight: a failure becomes a traffic jam", size=15, color=NAVY, bold=True)
text(s, 0.55, 4.65, 6.0, 1.8,
     ["- 1 of 4 workers failed: wait for the first token **4.0×** longer cluster-wide, though only **2.7%** of requests were on it (§3.1).",
      "- Restarted requests waited **24.0–29.4 s** for their first token (§3.2, Table 1, simulated)."], size=14, space=6)
box(s, 7.0, 1.8, 5.78, 4.4, [""], fill=WHITE, line=MGRAY)
text(s, 7.2, 1.9, 5.4, 0.35, "Three mechanisms (§4)", size=15, color=NAVY, bold=True)
text(s, 7.2, 2.35, 5.4, 3.7,
     ["1. **Load-aware KV checkpointing:** back up each request's KV cache to the CPU memory of a worker chosen by load, in the background.",
      "2. **Locality-aware recovery scheduling:** resume each interrupted request on its backup holder, unless that worker is overloaded.",
      "3. **Speculation-assisted recovery:** the restarting worker first loads a small draft model and helps a busy worker while the big model loads."],
     size=14, space=10)
source(s, 6.75, "Their simulator (§3) uses Llama-3-70B; the prototype is ~13K lines on SGLang v0.5.6, plus ~5K lines on the Vidur simulator (§5).")

# ================================================================ 18. LUMEN architecture
s = new_slide(18, "A gateway keeps every request's token history, and a central controller decides which worker backs up which request", D,
              kicker="RELATED WORK  ·  PAPER 3  ·  LUMEN  ·  ARCHITECTURE",
              notes="Gateway retains prompt and generated token IDs. Controller keeps a load table (queueing, capacity) and a placement table "
                    "(request -> holder). Workers stream only the new KV pages after each batch to the holder's CPU checkpoint store.")
box(s, 0.55, 3.05, 1.3, 0.9, ["Clients"], fill=LGRAY, line=MGRAY, size=14)
box(s, 2.3, 2.85, 2.1, 1.3, ["Gateway", "keeps prompt + generated token IDs"], fill=WHITE, line=NAVY, size=13)
arrow(s, 1.85, 3.5, 2.3, 3.5)
box(s, 5.6, 1.7, 5.0, 0.9, ["Controller (central)", "load table (queueing, capacity)  ·  placement table (request → holder)"],
    fill=LGRAY, line=NAVY, size=13)
wx = [5.0, 6.95, 8.9, 10.85]
for i, x in enumerate(wx):
    box(s, x, 3.3, 1.75, 0.75, [f"Worker {i + 1}: GPU", "serving + KV"], fill=LBLUE, line=BLUE, size=12)
    box(s, x, 4.05, 1.75, 0.65, ["CPU checkpoint store"], fill=LGRAY, line=MGRAY, size=11)
    arrow(s, 8.1, 2.6, x + 0.87, 3.3, color=GRAY, width=1, dashed=True, head=False)
arrow(s, 4.4, 3.5, 5.0, 3.67)
arrow(s, wx[0] + 1.75, 3.67, wx[2], 4.37, color=ORANGE, width=2.5)
text(s, 6.0, 4.75, 3.2, 0.35, "new KV pages of request r", size=12, color=ORANGE, bold=True)
text(s, 8.9, 4.75, 3.7, 0.35, "Worker 3 = holder of r's checkpoint", size=12, color=GRAY)
text(s, 0.55, 5.3, 12.2, 1.5,
     ["- Workers report load to the controller; the controller picks each request's holder and records it in the placement table.",
      "- After every prefill or decode batch, only the **newly generated KV pages** are sent, off the GPU's critical path.",
      "- Assumed: the gateway and controller stay up during recovery (§4.5)."], size=14, space=6)

# ================================================================ 19. LUMEN placement
s = new_slide(19, "Mechanism 1: each request's backup goes to the worker with the lowest weighted queueing delay and restore pressure", D,
              kicker="RELATED WORK  ·  PAPER 3  ·  LUMEN  ·  LOAD-AWARE KV CHECKPOINTING (§4.2)",
              notes="Score each candidate by queueing delay q_w and restore pressure p_w(r), weighted; pick the minimum. "
                    "The candidate set excludes only the serving worker -- quote it. That is our gap G1.")
box(s, 0.55, 1.85, 6.2, 1.25, ["score(w) = weighted sum of q_w and p_w(r)  →  holder = candidate with the lowest score"],
    fill=WHITE, line=NAVY, size=17)
text(s, 0.55, 3.3, 6.2, 2.4,
     ["- **q_w, queueing delay:** average wait on worker w from arrival to prefill start.",
      "- **p_w(r), restore pressure:** expected time to restore r's KV on w if a failure happens.",
      "- **Memory limit:** each worker has a host-memory budget for checkpoints (80 GB for Qwen3-14B, 160 GB for Qwen3-32B)."],
     size=15, space=9)
text(s, 7.2, 1.85, 5.6, 0.35, "The candidate set, in the paper's words", size=15, color=NAVY, bold=True)
text(s, 7.2, 2.3, 5.6, 1.6,
     "“The candidate set F(r) comprises all workers with sufficient storage to accommodate r's reserved KV footprint, excluding the worker currently serving r.”",
     size=16, color=NAVY, italic=True)
text(s, 7.2, 4.0, 5.6, 1.8,
     ["- It excludes the serving **worker**, not the serving **machine**.",
      "- Their own failure model includes node failures that take down all co-located workers (§2.2), and their 8-worker prototype has 2 workers per node (§6.1)."],
     size=15, space=8)
takeaway(s, 6.15, "So:", "a backup can sit on the same machine as the request it protects. This is our gap G1.", size=15)

# ================================================================ 20. LUMEN mechanisms 2 + 3
s = new_slide(20, "After a failure, requests resume on their backup holders, and the restarting worker helps through speculative decoding", D,
              kicker="RELATED WORK  ·  PAPER 3  ·  LUMEN  ·  RECOVERY (§4.3, §4.4)",
              notes="Mechanism 2: dispatch each request to its holder for KV reuse; if the holder would be overloaded, move the requests "
                    "with the shortest checkpoints elsewhere (cheapest to recompute). Mechanism 3: draft model on the restarting worker.")
box(s, 0.55, 1.85, 5.95, 4.3, [""], fill=WHITE, line=MGRAY)
text(s, 0.75, 1.95, 5.6, 0.35, "2. Locality-aware recovery scheduling", size=16, color=NAVY, bold=True)
text(s, 0.75, 2.45, 5.6, 3.6,
     ["- Each interrupted request goes to the worker holding its checkpoint and continues from the restored KV.",
      "- If a holder would be overloaded, some requests go elsewhere and are recomputed.",
      "- Chosen to move: those with the **shortest** checkpoints, the cheapest to recompute.",
      "- Several failures at once are handled as one recovery event."], size=15, space=9)
box(s, 6.83, 1.85, 5.95, 4.3, [""], fill=WHITE, line=MGRAY)
text(s, 7.03, 1.95, 5.6, 0.35, "3. Speculation-assisted recovery", size=16, color=NAVY, bold=True)
text(s, 7.03, 2.45, 5.6, 3.6,
     ["- Reloading the big model takes time, and the restarting worker would sit idle.",
      "- It first loads a small draft model (e.g. Qwen3-1.7B for Qwen3-14B) and pairs with one busy worker.",
      "- It proposes tokens that the busy worker verifies in one batch, so that worker answers faster.",
      "- One-to-one pairing prevents a verification bottleneck."], size=15, space=9)
takeaway(s, 6.35, "Note:", "LUMEN keeps exactly one checkpoint per request; if the holder also fails, the request is recomputed (§4.5). This is gap G2.", size=14)

# ================================================================ 21. LUMEN results
s = new_slide(21, "On real GPUs, LUMEN cut recovery time by 50–64% compared with restarting the lost requests", D,
              kicker="RELATED WORK  ·  PAPER 3  ·  LUMEN  ·  RESULTS (§6)",
              notes="Prototype: 4 nodes x 2 A800-80GB, 10 Gbps Ethernet. Two deployments. Baselines: Stop-and-Restart and Fixed-Checkpointing "
                    "(DejaVu-style). No measurable overhead when nothing fails. The 23.8% simulation result motivates G2.")
table(s, 0.55, 1.8, 12.23,
      [["Deployment (§6.1)", "vs restart: time to first token", "vs restart: recovery time", "vs fixed neighbour: recovery time"],
       ["4 workers, Qwen3-32B, 2 GPUs per worker", "−44.4%", "−50.0%", "−34.9%"],
       ["8 workers, Qwen3-14B, 1 GPU per worker", "−29.6%", "−64.1%", "−63.9%"],
       ["8 workers, 4 failed at once (Exp. A.4)", "−82.7%", "–", "–"]],
      [4.1, 2.75, 2.5, 2.88], size=14, row_h=0.52)
text(s, 0.55, 4.05, 12.2, 2.0,
     ["- Hardware: 4 nodes, each with 2 NVIDIA A800-80GB GPUs, linked by 10 Gbps Ethernet; 5 runs, 95% confidence intervals.",
      "- No measurable overhead when nothing fails (Exp. A.1).",
      "- In their simulation with 16 of 64 workers failed, **23.8%** of interrupted requests fell back to full recompute because the backup holder failed too (§6.3)."],
     size=15, space=9)
source(s, 6.75, "Cao, Lee et al., arXiv 2606.17787: §1, §6.1–6.3. Every number checked against the PDF.")

# ================================================================ 22. comparison table
s = new_slide(22, "Side by side: where each system keeps the backup, and which failures it survives", D, kicker="RELATED WORK  ·  COMPARISON",
              notes="Walk row by row. Point out: KevlarFlow already uses other nodes, so cross-machine copies alone are not new; "
                    "the combination with load-awareness, and split serving, are.")
rows = [["", "DéjàVu", "GhostServe", "KevlarFlow", "LUMEN", "Ours (planned)"],
        ["Setting", "pipeline stages", "one server, TP = 8", "load-balancing group of nodes", "independent workers", "independent workers + split P/D"],
        ["Backup form", "full KV copy", "erasure-coded parity", "full KV copy", "full KV copy", "full copy + prefill-side copy"],
        ["Backup location", "next worker's CPU (ring)", "same server's host memory", "other nodes' GPU memory", "CPU of a worker chosen by load", "CPU of a worker on another machine, chosen by load"],
        ["Load-aware placement", "no", "–", "no (LUMEN §7)", "yes", "yes"],
        ["Survives a machine crash", "only if neighbour is elsewhere", "no", "yes", "not guaranteed", "yes, by design"],
        ["Split prefill/decode FT", "no", "“open question”", "no", "no", "yes (main goal)"]]
table(s, 0.55, 1.75, 12.23, rows, [2.15, 1.85, 1.85, 2.0, 2.0, 2.38], size=12.5, row_h=0.62, bold_col0=True)
source(s, 6.55, "Sources: each paper (slides 10–22); KevlarFlow arXiv 2601.22438 (replicates KV to other nodes' GPU memory); LUMEN §7 on KevlarFlow.")

# ================================================================ 23. gaps
s = new_slide(23, "LUMEN's own text shows three gaps that our project targets", D, kicker="RELATED WORK  ·  GAPS IN THE BASE PAPER",
              notes="Quote each gap with its section. G1 and G3 are ours; G2 is supported by their 23.8%. G4 is too standard to be a contribution.")
table(s, 0.55, 1.75, 12.23,
      [["Gap", "Evidence in LUMEN", "Where"],
       ["G1: backup can share the machine", "Candidates exclude only the serving worker; node failures take down all co-located workers; their 8-worker prototype has 2 workers per node", "§4.2, §2.2, §6.1"],
       ["G2: one backup per request", "“maintains a single KV checkpoint per request … we defer multi-checkpoint replication to future work”; 23.8% fall back to recompute with 16 of 64 failed", "§4.5, §6.3"],
       ["G3: no split prefill/decode", "Every worker runs prefill and decode together (Sarathi-Serve scheduler); disaggregated serving is not mentioned", "§5"],
       ["G4: central parts assumed up", "“assumes the gateway and controller remain operational during recovery” (standard replication; not our focus)", "§4.5"]],
      [3.0, 7.4, 1.83], size=13, row_h=0.85, bold_col0=True)
takeaway(s, 6.15, "Our project:", "G1 (machine-aware, load-aware placement) and G3 (fault tolerance for split serving). G2 is future work.", size=15)

# ================================================================ 24. has anyone done it
s = new_slide(24, "Placing copies on different machines is old in storage; keeping in-flight KV safe in split serving is still open", D, kicker="RELATED WORK  ·  IS THE GAP STILL OPEN?",
              notes="Say first that rack-aware placement is old (GFS, HDFS, CRUSH, Copysets) and KevlarFlow already copies KV to other nodes. "
                    "Then the evidence it is open: survey, GhostServe quote, vLLM lease. Say the vLLM sentence slowly. End with the dated narrow claim.")
text(s, 0.55, 1.75, 6.0, 0.35, "Done before (we build on it)", size=16, color=NAVY, bold=True)
text(s, 0.55, 2.2, 6.0, 3.6,
     ["- **GFS** (SOSP 2003), **HDFS** (MSST 2010): replicas on different racks.",
      "- **CRUSH / Ceph** (SC 2006): replica placement across failure domains.",
      "- **Copysets** (USENIX ATC 2013): placement against correlated failures.",
      "- **KevlarFlow** (2026): KV replicas in other nodes' GPU memory, but not load-aware (LUMEN §7) and no split serving.",
      "- **LUMEN** (2026): load-aware, but may use the same machine."], size=14, space=8)
text(s, 7.0, 1.75, 5.8, 0.35, "Still open (evidence)", size=16, color=NAVY, bold=True)
text(s, 7.0, 2.2, 5.8, 3.6,
     ["- KV-cache survey (2026): “no surveyed system provides a documented, recoverable KV-state contract across node or store failure.”",
      "- GhostServe (2026, §8): fault tolerance for prefill and decode workers “remains an open question.”",
      "- **vLLM split serving today:** the prefill side keeps the KV blocks only until decode reads them (lease, default 30 s); if decode crashes, prefill frees them."],
     size=14, space=8)
takeaway(s, 5.85, "Our claim (as of 12 Oct 2026):", "we found no system that keeps the prefill-side KV as a backup in split serving, or that places KV "
         "backups both by load and on a different machine. The free copy exists, and it is discarded exactly when it would be needed.", size=14)
source(s, 6.75, "Survey arXiv 2607.02574; GhostServe §8; vLLM docs “NIXL KV cache lease” (earlier: fixed 480 s timeout).")

# ================================================================ 25. our idea
s = new_slide(25, "Our idea: keep the prefill-side copy as a free backup, and place other backups by load on a different machine", D, kicker="PROPOSED IDEA",
              notes="Main: in split serving the KV already exists on the prefill machine after the hand-off; keep it a bit longer. If the decode "
                    "machine fails, restore from there onto a new decode worker. Supporting: machine-aware + load-aware placement.")
box(s, 0.55, 1.85, 3.5, 1.5, ["Machine 1: prefill GPU", "after the hand-off, keeps its copy of the KV cache"], fill=LBLUE, line=BLUE, size=13)
box(s, 5.0, 1.85, 3.2, 1.5, ["Machine 2: decode GPU", "fails while generating"], fill=WHITE, line=RED, dashed=True, size=13)
box(s, 9.2, 1.85, 3.55, 1.5, ["Machine 3: new decode GPU", "continues from the restored KV"], fill=LBLUE, line=BLUE, size=13)
arrow(s, 4.05, 2.35, 5.0, 2.35, color=ORANGE, width=2.5)
text(s, 4.05, 1.92, 1.0, 0.4, "hand-off", size=11, color=ORANGE, align=PP_ALIGN.CENTER)
arrow(s, 2.3, 3.35, 2.3, 3.75, color=BLUE, width=2, head=False)
arrow(s, 2.3, 3.75, 10.97, 3.75, color=BLUE, width=2, head=False)
arrow(s, 10.97, 3.75, 10.97, 3.35, color=BLUE, width=2)
text(s, 4.6, 3.8, 4.5, 0.35, "restore from the prefill-side copy instead of recomputing", size=13, color=BLUE, bold=True, align=PP_ALIGN.CENTER)
text(s, 0.55, 4.4, 6.0, 0.35, "Main contribution: fault tolerance for split serving", size=15, color=NAVY, bold=True)
text(s, 0.55, 4.8, 6.0, 1.9,
     ["- Hard parts: how long to keep the copy and what to evict; tokens made after the hand-off; avoiding a recovery storm on one prefill machine."],
     size=14, space=6)
text(s, 7.0, 4.4, 5.8, 0.35, "Supporting piece: smarter placement", size=15, color=NAVY, bold=True)
text(s, 7.0, 4.8, 5.8, 1.9,
     ["- Requests without a prefill copy get a backup on a **different machine**, chosen **by load**.",
      "- The rule itself is simple (like HDFS); the work is showing when it matters and combining it with load balance."],
     size=14, space=6)

# ================================================================ 26. simulation
s = new_slide(26, "In simulation, machine-aware placement loses no backups when one 8-GPU machine crashes; LUMEN-style loses 11.2%", D, kicker="PRELIMINARY RESULTS  ·  SIMULATION",
              notes="64 GPUs, 400 trials, fixed seed. Simulator matches exact formulas and reproduces LUMEN's 23.8% (15/63). "
                    "Honest: for random single-GPU crashes all rules are equal; it only counts lost backups, no timing.")
picture(s, "figures/fig2_single_machine_vs_k.png", 0.55, 1.75, h=4.6)
table(s, 7.85, 1.85, 4.93, [["GPUs per machine", "2", "4", "8"],
                            ["Fixed neighbour", "50%", "75%", "87.5%"],
                            ["LUMEN-style", "1.4%", "4.8%", "11.2%"],
                            ["Machine-aware", "0%", "0%", "0%"]],
      [2.2, 0.9, 0.9, 0.93], size=14, row_h=0.48)
text(s, 7.85, 3.95, 4.93, 2.3,
     ["- Share of interrupted requests whose backup was also lost; 64 GPUs, 400 trials, 95% CI ≤ 0.4%.",
      "- Checked against exact formulas; reproduces LUMEN's 23.8% (= 15/63).",
      "- For random single-GPU crashes all rules are equal: machine-awareness matters only for machine crashes."],
     size=13, space=7)
source(s, 6.75, "Our simulator: sim/placement_sim.py; results/sim/2026-10-05_placement_sweep.csv (git f184e3e). Counts lost backups only, no timing.")

# ================================================================ 27. lab results
s = new_slide(27, "On our lab GPU, restoring a lost KV cache from a copy is 2–32× faster than recomputing it", D, kicker="PRELIMINARY RESULTS  ·  LAB GPU",
              notes="Restore from CPU via vLLM KV offloading vs recompute; every request checked with vLLM counters. Crash test: without a backup "
                    "cut-off requests froze 0.38 s / 0.96 s and the server took ~31 s to return. Limits: one GPU, same-machine restore, small models.")
picture(s, "figures/2026-10-05_rvr2_restore_vs_recompute.png", 1.6, 1.68, h=4.15)
text(s, 0.55, 6.05, 12.23, 0.75,
     "Crash test without a backup (2 servers on 1 GPU): cut-off requests froze **0.38 s** (10 req/s) and **0.96 s** (16 req/s) on average; the crashed server needed **~31 s** to return. "
     "Setup: RTX A4000 16 GB, vLLM 0.31.0, Qwen2.5; restore is from the same machine's CPU memory.", size=13)
source(s, 6.8, "results/lab/2026-10-05_rvr2_*_summary.csv, results/lab/2026-10-05_kill_w1_r{10,16}_summary.csv; 3–5 runs each, 95% CI.")

# ================================================================ 28. done + plan
s = new_slide(28, "Done so far, and the plan to the final report on 28 November", B, kicker="PLAN",
              notes="Left: what is done. Right: plan with the 23 Oct go/no-go check and the fallback.")
text(s, 0.55, 1.75, 5.6, 0.35, "Done", size=16, color=NAVY, bold=True)
text(s, 0.55, 2.2, 5.6, 4.2,
     ["- Read and compared 10 papers; 3 in depth.",
      "- Placement simulator (64 GPUs, 4 policies), checked against exact formulas.",
      "- Lab: vLLM on the RTX A4000 (WSL2); crash harness that kills only our own processes.",
      "- Measured: normal latency, crash cost without backup, restore vs recompute (3 models)."], size=15, space=9)
table(s, 6.5, 1.8, 6.28,
      [["When", "What"],
       ["15–18 Oct", "Read vLLM's KV connector code; design note for copying a request's KV to another server"],
       ["19–25 Oct", "Backup + restore of one request across two servers"],
       ["23 Oct", "Check: back up, kill the server, resume from the backup (else: simulation-focused study)"],
       ["26 Oct – 13 Nov", "Placement policies in the prototype; experiments, ≥ 5 runs each"],
       ["16–22 Nov", "Split prefill/decode: keep the prefill-side copy"],
       ["28 Nov", "Final report"]],
      [1.6, 4.68], size=13, row_h=0.6)

# ================================================================ 29. questions
s = new_slide(29, "Questions for you, sir", D, notes="(To be edited by Devansh.)")
text(s, 0.55, 1.85, 12.2, 4.5,
     ["- Can we get more GPUs, ideally on two or more separate machines? One shared GPU cannot show machine crashes.",
      "- Is the focus right: split-serving fault tolerance as the main contribution, placement as the supporting piece?"], size=18, space=14)

# ================================================================ 30. references
s = new_slide(30, "References", B, notes="Only point to it; do not read it.")
refs = ["[1] Z. Cao, P. P. C. Lee et al. LUMEN: Coordinated Failure Recovery for Distributed LLM Serving. arXiv 2606.17787, 2026.",
        "[2] F. Strati, S. McAllister, A. Phanishayee, J. Tarnawski, A. Klimovic. DéjàVu: KV-cache Streaming for Fast, Fault-tolerant Generative LLM Serving. ICML 2024 (arXiv 2403.01876).",
        "[3] S. Jayakody, Y. Zhao, C. Nehate, J. Wang. GhostServe: A Lightweight Checkpointing System in the Shadow for Fault-Tolerant LLM Serving. MLSys 2026 (arXiv 2605.00831).",
        "[4] S. Qian, K. Liu, P. C. Sruthi, L. Tan, Y. Zhang. Towards Resiliency in Large Language Model Serving with KevlarFlow. arXiv 2601.22438, 2026.",
        "[5] W. Kwon et al. Efficient Memory Management for Large Language Model Serving with PagedAttention. SOSP 2023.",
        "[6] Y. Zhong et al. DistServe: Disaggregating Prefill and Decoding for Goodput-optimized LLM Serving. OSDI 2024.",
        "[7] P. Patel et al. Splitwise: Efficient Generative LLM Inference Using Phase Splitting. ISCA 2024.",
        "[8] A. Agrawal et al. Taming Throughput-Latency Tradeoff in LLM Inference with Sarathi-Serve. OSDI 2024.",
        "[9] R. Qin et al. Mooncake: A KVCache-centric Disaggregated Architecture for LLM Serving. FAST 2025.",
        "[10] From Tensor Buffer to Distributed Memory Hierarchy: A Survey of KV Cache Management for LLM Serving. arXiv 2607.02574, 2026.",
        "[11] S. Ghemawat et al. The Google File System. SOSP 2003.   [12] K. Shvachko et al. The Hadoop Distributed File System. MSST 2010.",
        "[13] S. Weil et al. CRUSH: Controlled, Scalable, Decentralized Placement of Replicated Data. SC 2006.",
        "[14] A. Cidon et al. Copysets: Reducing the Frequency of Data Loss in Cloud Storage. USENIX ATC 2013.",
        "[15] vLLM documentation: NIXL KV cache lease (docs.vllm.ai)."]
text(s, 0.55, 1.75, 12.23, 5.2, refs, size=12, space=4)

out = os.path.join(HERE, "CSD493_MidSem_12Oct.pptx")
prs.save(out)
print("wrote", out, len(prs.slides), "slides")
