"""
build_midterm_deck.py -- 18-slide mid-term deck (20 Oct 2026), rebuilt on the new base paper
(DistServe, OSDI 2024) after the advisor's feedback of 12 Oct:
  - base paper must be peer-reviewed, every setup choice explainable (LUMEN dropped as base);
  - fundamentals must be answerable: K/V/token, replicas, why 16K, why several servers,
    why prefill/decode split or not, different GPUs, a slow server (slides 4-6).

Style as the 12 Oct deck (build_midsem_deck.py): one message per slide as a sentence headline,
editable PowerPoint shapes, sources on the slide. Every result number is read from results/.

USAGE
    python slides/build_midterm_deck.py      # -> slides/CSD493_MidTerm_FTLLMServing.pptx
"""

import csv
import os
import re

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

NAVY, BLUE, LBLUE = "1F2A44", "2F5B8F", "DBE8F7"
GRAY, LGRAY, MGRAY = "555555", "F1F2F4", "C9CED6"
RED, ORANGE, LORANGE, INK = "C0392B", "C4622D", "FBE3D6", "222222"
GREEN, LGREEN = "2F855A", "DCF2E3"
WHITE = "FFFFFF"
TOTAL = 18
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "CSD493_MidTerm_FTLLMServing.pptx")
D, A, B = "Devansh", "Anamika", "Abhinav"

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


# ---------------------------------------------------------------- results (read, never typed)

def read_csv(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def mean_ci(rel):
    rows = read_csv(rel)
    return next(r for r in rows if r["run_id"] == "mean"), next(r for r in rows if r["run_id"] == "ci95")


K10, K10CI = mean_ci("results/lab/2026-10-05_kill_w1_r10_summary.csv")
K16, K16CI = mean_ci("results/lab/2026-10-05_kill_w1_r16_summary.csv")
RVR = {m: {int(r["length"]): r for r in read_csv(f"results/lab/2026-10-05_rvr2_{m}_summary.csv")}
       for m in ("0.5b", "1.5b", "3b")}
SIM = read_csv("results/sim/2026-10-05_placement_sweep.csv")
KV_BPT = {"0.5b": 2 * 24 * 2 * 64 * 2, "1.5b": 2 * 28 * 2 * 128 * 2, "3b": 2 * 36 * 2 * 128 * 2}


def sim_lost(k, policy):
    r = next(r for r in SIM if (r["workers_per_machine"], r["failure_mode"], r["failures"], r["policy"])
             == (str(k), "machine", "1", policy))
    return 100 * float(r["lost_backup_mean"])


def rgb(h):
    return RGBColor.from_string(h)


# ---------------------------------------------------------------- helpers (as in build_midsem_deck.py)

def runs(par, txt, size, color=INK, bold=False, italic=False):
    """Add text to a paragraph; **bold** segments are bold, _{x} is a subscript."""
    for part in re.split(r"(\*\*[^*]+\*\*|_\{[^}]+\})", txt):
        if not part:
            continue
        b, sub = bold, False
        if part.startswith("**"):
            part, b = part[2:-2], True
        elif part.startswith("_{"):
            part, sub = part[2:-1], True
        r = par.add_run()
        r.text = part
        r.font.size, r.font.name = Pt(size), "Calibri"
        r.font.bold, r.font.italic = b, italic
        r.font.color.rgb = rgb(color)
        if sub:
            r.font._element.set("baseline", "-25000")


def text(slide, x, y, w, h, lines, size=16, color=INK, bold=False, italic=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space=4):
    """Text box; a line starting with '- ' is a bullet."""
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
        bullet = line.startswith("- ")
        runs(p, ("•  " + line[2:]) if bullet else line, size, color, bold, italic)
    return tb


def box(slide, x, y, w, h, lines, fill=WHITE, line=NAVY, size=14, color=INK, dashed=False,
        bold_first=True, align=PP_ALIGN.CENTER, width=1.25, anchor=MSO_ANCHOR.MIDDLE):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.shadow.inherit = False
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(fill)
    s.line.color.rgb = rgb(line)
    s.line.width = Pt(width)
    if dashed:
        s.line.dash_style = 4
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = Inches(0.04)
    lines = lines if isinstance(lines, list) else [lines]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(2)
        runs(p, ln, size, color, bold=(bold_first and i == 0 and len(lines) > 1))
    return s


def arrow(slide, x1, y1, x2, y2, color=NAVY, width=1.5):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = rgb(color)
    c.line.width = Pt(width)
    ln = c.line._get_or_add_ln()
    tail = etree.SubElement(ln, "{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd")
    tail.set("type", "triangle")
    return c


def table(slide, x, y, w, rows, col_w, size=13, row_h=0.36, header=True, bold_col0=False):
    gf = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w), Inches(row_h * len(rows)))
    tbl = gf.table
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
            runs(cell.text_frame.paragraphs[0], val, size, WHITE if head else INK,
                 bold=head or (bold_col0 and j == 0))
    return tbl


def picture(slide, rel, x, y, w=None, h=None):
    kw = {"width": Inches(w)} if w else {"height": Inches(h)}
    return slide.shapes.add_picture(os.path.join(ROOT, rel), Inches(x), Inches(y), **kw)


def new_slide(headline, presenter, kicker=None, notes="", head_size=26):
    s = prs.slides.add_slide(BLANK)
    n = len(prs.slides)
    top = 0.32
    if kicker:
        text(s, 0.55, 0.22, 12.2, 0.3, kicker, size=12, color=BLUE, bold=True)
        top = 0.5
    text(s, 0.55, top, 12.25, 1.0, headline, size=head_size, color=NAVY, bold=True)
    rule = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.55), Inches(1.5), Inches(12.78), Inches(1.5))
    rule.line.color.rgb = rgb(MGRAY)
    text(s, 0.55, 7.08, 9, 0.3, "CSD493 Mid-Term Review  ·  Fault-tolerant prefill/decode-disaggregated LLM serving",
         size=10, color="888888")
    text(s, 11.3, 7.08, 1.48, 0.3, f"{n} / {TOTAL}", size=10, color="888888", align=PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = f"Presenter: {presenter}. " + notes
    return s


def takeaway(slide, y, label, body, size=15):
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
text(s, 1.0, 1.0, 11.6, 1.5, "Fault-Tolerant Prefill/Decode-Disaggregated LLM Serving", size=36, color=NAVY, bold=True)
text(s, 1.0, 2.55, 11.6, 0.6, "Reusing the prefill-side KV cache as a backup, building on DistServe (OSDI 2024)",
     size=20, color=GRAY)
ln_ = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(1.0), Inches(3.42), Inches(5.2), Inches(3.42))
ln_.line.color.rgb = rgb(BLUE); ln_.line.width = Pt(1.5)
text(s, 1.0, 3.7, 6, 1.4, ["Devansh Pandey (2310110461)", "Anamika Pal (2310110037)", "Abhinav Bachchas (2310110383)"],
     size=18, space=6)
text(s, 7.2, 3.7, 5.5, 1.6, ["Advisor: Dr. Archit Somani", "CSD493 Project-1, Monsoon 2026",
                              "Department of CSE, Shiv Nadar University", "Mid-term review, October 2026"],
     size=16, color=GRAY, space=6)
s.notes_slide.notes_text_frame.text = "Presenter: Devansh. Team, topic in one sentence."

# ================================================================ 2. what changed
s = new_slide("Since the last review we rebuilt the project on a peer-reviewed base paper and checked every claim",
              D, kicker="OVERVIEW",
              notes="Say openly: last time the base paper was a preprint with unexplained choices. Show what changed. "
                    "Then the flow of this talk.")
table(s, 0.55, 1.8, 7.4,
      [["", "12 Oct review", "Now"],
       ["Base paper", "LUMEN (arXiv preprint, not peer-reviewed)", "**DistServe, OSDI 2024** (1,075 citations, public code)"],
       ["Setup choices", "8 GPUs, 16K tokens: not explained", "Every choice checked: DistServe's and ours (slides 8, 13)"],
       ["Basics", "Not answered well", "K/V, replicas, P/D split, servers, stragglers (slides 4–6)"],
       ["Gap", "Claimed", "Checked: OSDI '26, ATC '26, SOSP '25, ASPLOS '26 + 2026 preprints"],
       ["Novelty", "Placement only", "+ 8-bit backups, load-and-recompute restore, fault propagation"]],
      [1.6, 2.6, 3.2], size=12.5, row_h=0.62, bold_col0=True)
text(s, 8.4, 1.8, 4.4, 0.35, "Flow of this talk", size=16, color=NAVY, bold=True)
for i, (t, d) in enumerate([("Problem", "3"), ("Basics", "4–6"), ("Base paper and gap", "7–10"),
                            ("Our idea", "11–12"), ("Setup and first results", "13–16"), ("Plan", "17")]):
    box(s, 8.4, 2.3 + i * 0.68, 4.4, 0.55, [f"**{t}**   {'slides' if '–' in d else 'slide'} {d}"], fill=LBLUE if i % 2 == 0 else WHITE,
        line=BLUE, size=14, bold_first=False, align=PP_ALIGN.LEFT)
takeaway(s, 6.35, "Rule we follow now:", "base paper peer-reviewed at a top systems venue; preprints only as labelled "
         "related work; every number from our results or a cited section.", size=14)

# ================================================================ 3. problem statement
s = new_slide("Problem: when a decode instance or its machine fails, every in-flight request loses its KV cache and "
              "today can only be recomputed", D, kicker="PROBLEM STATEMENT",
              notes="Read the statement. Point at the diagram: the prefill side HAD the full copy and freed it. Scope.")
text(s, 0.55, 1.75, 6.2, 0.35, "Problem statement", size=16, color=NAVY, bold=True)
text(s, 0.55, 2.15, 6.2, 1.9,
     "In prefill/decode-disaggregated LLM serving, make decode-instance and whole-machine failures recoverable: reuse "
     "the prefill-side KV copy as a backup, keep it where a machine failure cannot destroy it, and restore from it "
     "faster than recomputing, even over a slow network.", size=17)
text(s, 0.55, 4.15, 6.2, 0.35, "Scope", size=16, color=NAVY, bold=True)
text(s, 0.55, 4.55, 6.2, 2.2,
     ["- **Failures:** fail-stop crash of a decode instance (process) or a whole machine. Not Byzantine.",
      "- **Setting:** LLM serving (inference), prefill and decode on different instances.",
      "- **Success:** less recomputation, faster recovery, no slowdown when nothing fails."], size=15, space=8)
box(s, 7.1, 1.9, 2.6, 2.0, [""], fill=WHITE, line=MGRAY, dashed=True)
text(s, 7.2, 1.95, 2.4, 0.3, "Machine A", size=12, color=GRAY, bold=True)
box(s, 7.3, 2.45, 2.2, 1.2, ["Prefill instance", "builds the prompt's KV cache"], fill=LBLUE, line=BLUE, size=12)
box(s, 10.2, 1.9, 2.6, 2.0, [""], fill=WHITE, line=RED, dashed=True)
text(s, 10.3, 1.95, 2.4, 0.3, "Machine B (fails)", size=12, color=RED, bold=True)
box(s, 10.4, 2.45, 2.2, 1.2, ["Decode instance", "generates the answer"], fill=LBLUE, line=BLUE, size=12)
arrow(s, 9.5, 3.05, 10.4, 3.05, color=ORANGE, width=2.2)
text(s, 7.1, 4.05, 5.7, 1.2,
     ["- At hand-off the KV cache exists on **both** sides; the prefill copy is then freed.",
      "- vLLM today, on a failed KV load: **fail** the request or **recompute** the whole prompt."],
     size=13.5, color=GRAY, space=6)

# ================================================================ 4. basics: tokens, K, V, KV cache
s = new_slide("A token's Key and Value never change once computed, so the server stores them: that store is the KV cache",
              A, kicker="BASICS  ·  TOKENS, KEYS, VALUES",
              notes="Example: 'The cat sat' = 3 tokens. Each layer makes Q (what I look for), K (how I can be found), "
                    "V (what I pass on). The new token's Q is compared with all earlier K; the scores weight their V. "
                    "Earlier K and V never change, so we store them. Why 16K: size grows linearly with length.")
for i, tok in enumerate(["The", "cat", "sat"]):
    x = 0.7 + i * 1.6
    box(s, x, 1.85, 1.3, 0.55, [f"“{tok}”"], fill=LGRAY, line=MGRAY, size=15)
    box(s, x, 2.6, 0.6, 0.5, ["K"], fill=LORANGE, line=ORANGE, size=14)
    box(s, x + 0.7, 2.6, 0.6, 0.5, ["V"], fill=LORANGE, line=ORANGE, size=14)
box(s, 0.55, 2.5, 4.7, 0.72, [""], fill=WHITE, line=ORANGE, dashed=True, width=1.0)
s.shapes[-1].fill.background()
text(s, 0.6, 3.25, 4.6, 0.3, "stored = KV cache (one K and V per token, per layer)", size=11.5, color=ORANGE)
box(s, 5.6, 1.85, 1.3, 0.55, ["“on”"], fill=LBLUE, line=BLUE, size=15)
box(s, 5.95, 2.6, 0.6, 0.5, ["Q"], fill=LBLUE, line=BLUE, size=14)
arrow(s, 5.95, 2.85, 5.25, 2.85, color=BLUE)
text(s, 5.35, 3.25, 2.0, 0.6, "new token's query looks at all stored keys", size=11.5, color=BLUE)
text(s, 0.55, 3.95, 6.9, 2.6,
     ["- **Token:** a word or word piece. “The cat sat” is 3 tokens.",
      "- **Q, K, V:** each attention layer turns every token into a query (what it looks for), a key (how it can be "
      "found) and a value (what it passes on).",
      "- To generate the next token, its Q is compared with all earlier K; the scores weight their V.",
      "- Earlier K and V never change, so recomputing them every step would be waste."],
     size=14.5, space=6)
text(s, 7.75, 1.75, 5.0, 0.35, "How big is it?", size=16, color=NAVY, bold=True)
text(s, 7.75, 2.12, 5.0, 0.4, "bytes per token = 2 × layers × KV heads × head dim × 2 bytes", size=13.5, color=GRAY)
rows = [["Model", "per token", "16,384-token prompt"]]
for m, name in (("0.5b", "Qwen2.5-0.5B"), ("1.5b", "Qwen2.5-1.5B"), ("3b", "Qwen2.5-3B")):
    rows.append([name, f"{KV_BPT[m] / 1024:.0f} KB", f"{KV_BPT[m] * 16384 / 1e6:.0f} MB"])
llama = 2 * 80 * 8 * 128 * 2
rows.append(["Llama-3-70B", f"{llama / 1024:.0f} KB", f"{llama * 16384 / 1e9:.1f} GB"])
table(s, 7.75, 2.6, 5.0, rows, [2.0, 1.3, 1.7], size=13, row_h=0.4)
text(s, 7.75, 4.75, 5.0, 1.6,
     ["**Why look at 16K tokens?** The KV cache grows linearly with length, so long prompts are where losing or moving "
      "it costs most. We do not fix one length: we sweep 512 → 16,384 tokens and show the trend."], size=13.5)
source(s, 6.7, "Vaswani et al., NeurIPS 2017 (attention). Sizes from each model's config file (FP16). Llama-3-70B: 80 layers, 8 KV heads, 128 dims.")

# ================================================================ 5. basics: prefill vs decode, same vs separate
s = new_slide("Prefill is limited by compute and decode by memory bandwidth, so on one GPU they slow each other down",
              A, kicker="BASICS  ·  WHY SPLIT PREFILL AND DECODE (AND WHY NOT)",
              notes="The reason to split is NOT data size. Two phases need different resources and interfere. "
                    "Same server has real advantages too: no KV transfer, simpler, better utilisation.")
box(s, 0.55, 1.8, 1.4, 0.8, ["Prompt"], fill=LGRAY, line=MGRAY, size=15)
box(s, 2.25, 1.8, 4.2, 0.8, ["Prefill: whole prompt at once", "many tokens in parallel → compute-bound"],
    fill=LBLUE, line=BLUE, size=13)
box(s, 6.75, 1.8, 4.2, 0.8, ["Decode: one token per step", "reads the whole KV cache each step → memory-bound"],
    fill=LBLUE, line=BLUE, size=13)
box(s, 11.25, 1.8, 1.5, 0.8, ["Answer"], fill=LGRAY, line=MGRAY, size=15)
arrow(s, 1.95, 2.2, 2.25, 2.2); arrow(s, 6.45, 2.2, 6.75, 2.2); arrow(s, 10.95, 2.2, 11.25, 2.2)
table(s, 0.55, 2.95, 12.23,
      [["", "Same server (colocated)", "Separate instances (disaggregated, DistServe)"],
       ["Advantages", "No KV transfer; simple; one GPU pool, high utilisation; a failure stays inside one instance",
        "No interference; each phase gets its own GPU count and parallelism"],
       ["Costs", "A long prompt stalls other users' next tokens; chunked prefill (Sarathi-Serve) reduces this "
                 "but does not remove it", "KV cache must be copied (≈1.13 GB for one 512-token OPT-66B request); "
                                       "a decode failure affects the prefill instances that feed it"],
       ["Best when", "Few GPUs, short prompts, throughput matters most", "Many GPUs, strict latency targets (TTFT and TPOT)"]],
      [1.6, 5.1, 5.53], size=13, row_h=0.72, bold_col0=True)
takeaway(s, 6.1, "Corrected answer:", "the reason for splitting is different resource needs plus interference, "
         "not the size of the data; with one or few GPUs, colocation can be the better choice (DistServe §7).", size=14)
source(s, 6.75, "DistServe §2.3, §3.3, §7 (OSDI 2024); Sarathi-Serve (OSDI 2024).")

# ================================================================ 6. basics: four DS questions
s = new_slide("Four distributed-systems questions from the last review, answered from first principles", A,
              kicker="BASICS  ·  REPLICAS, SERVERS, DIFFERENT GPUs, SLOW SERVERS",
              notes="One example per box. Replicas: two meanings. Servers: fit, throughput, fault isolation, but slow links. "
                    "Different GPUs: Splitwise. Slow server: whole TP/PP group waits; router detects and moves requests.")
qa = [("What are replicas?",
       ["**Model replica:** a full copy of the model serving requests on its own GPUs. More replicas = more throughput, "
        "and one failing does not stop the service.",
        "**Backup replica:** a copy of one request's KV cache elsewhere (primary–backup, like HDFS block replicas)."]),
      ("Why several servers, not one?",
       ["A model may not fit (70B in FP16 ≈ 140 GB > one 80 GB GPU); one server cannot serve all users; one server "
        "failing should not stop everything.",
        "Price: links between servers are much slower than NVLink inside one, so tight parallelism stays inside a server."]),
      ("Why connect different GPUs?",
       ["Match hardware to the phase: compute-strong GPUs for prefill, memory-strong or cheaper GPUs for decode "
        "(Splitwise, ISCA 2024). Lower cost, reuse old GPUs.",
        "Price: harder scheduling; in tensor parallelism the slowest GPU sets the pace."]),
      ("What if a server slows down?",
       ["A straggler (gray failure). In tensor/pipeline parallelism every step waits for the slowest member, so the "
        "whole group slows.",
        "Across independent replicas only its requests slow: detect it (latency, heartbeats) and re-route or migrate "
        "requests (Llumnix, OSDI 2024)."])]
for i, (q, ans) in enumerate(qa):
    x, y = 0.55 + (i % 2) * 6.2, 1.75 + (i // 2) * 2.6
    box(s, x, y, 6.0, 2.45, [""], fill=WHITE, line=MGRAY)
    text(s, x + 0.15, y + 0.08, 5.7, 0.4, q, size=16, color=NAVY, bold=True)
    text(s, x + 0.15, y + 0.52, 5.7, 1.9, ["- " + a for a in ans], size=13, space=5)
source(s, 6.82, "Splitwise: Patel et al., ISCA 2024. Llumnix: Sun et al., OSDI 2024. HDFS: Shvachko et al., MSST 2010.")

# ================================================================ 7. DistServe card + architecture
s = new_slide("Base paper: DistServe runs prefill and decode on separate instances; decode pulls the KV cache when ready",
              D, kicker="BASE PAPER  ·  DistServe (OSDI 2024)",
              notes="Why this paper passes the rule: OSDI, highly cited, code public. Architecture: controller, prefill with "
                    "shortest queue, decode least loaded, pull-based transfer: prefill GPU memory is the queue.")
box(s, 0.55, 1.75, 5.0, 4.4, [""], fill=LGRAY, line=MGRAY)
text(s, 0.75, 1.85, 4.6, 4.2,
     ["**DistServe: Disaggregating Prefill and Decoding for Goodput-optimized LLM Serving**",
      "Zhong, Liu, Chen, Hu, Zhu, Liu, Jin, Zhang",
      "Peking University, StepFun, UC San Diego",
      "**Venue:** OSDI 2024 (peer-reviewed)",
      "**Citations:** 1,075 (Semantic Scholar, 12 Oct 2026)",
      "**Code:** github.com/LLMServe/DistServe (Apache-2.0)",
      "**Testbed:** 4 nodes × 8 A100-80GB, 25 Gbps between nodes",
      "**Result:** 7.4× more requests or 12.6× tighter SLOs than prior systems, > 90% of requests within latency targets"],
     size=13.5, space=7)
box(s, 6.1, 1.95, 2.0, 0.75, ["Controller", "FCFS"], fill=WHITE, line=NAVY, size=13)
box(s, 6.1, 3.3, 2.6, 1.2, ["Prefill instance", "shortest queue; keeps KV in GPU until pulled"], fill=LBLUE, line=BLUE, size=12)
box(s, 10.0, 3.3, 2.6, 1.2, ["Decode instance", "least loaded; pulls KV when it has room"], fill=LBLUE, line=BLUE, size=12)
arrow(s, 7.1, 2.7, 7.1, 3.3); arrow(s, 8.1, 2.33, 11.2, 3.3)
arrow(s, 8.7, 3.9, 10.0, 3.9, color=ORANGE, width=2.2)
text(s, 8.65, 3.42, 1.4, 0.4, "KV pull", size=12, color=ORANGE, bold=True, align=PP_ALIGN.CENTER)
text(s, 6.1, 4.75, 6.7, 1.4,
     ["- **Placement:** with fast links, prefill and decode on any nodes (Alg. 1); with slow links, the prefill and "
      "decode parts of the same stage on the **same node** (Alg. 2).",
      "- KV transfer < 0.1% of latency in their setup (§6.3)."], size=13.5, space=6)
source(s, 6.75, "Zhong et al., OSDI 2024: §4.1–4.3 (architecture, placement), §6.1 (testbed), §6.3 (transfer), abstract (results).")

# ================================================================ 8. DistServe setup choices
s = new_slide("We checked each DistServe setup choice: most are justified, some are not, and it struggles with few GPUs",
              A, kicker="BASE PAPER  ·  IS EVERY CHOICE EXPLAINED?",
              notes="The lesson from LUMEN: check if the paper explains its choices. Say which are weak. Then: we do not run "
                    "DistServe's code (32 GPUs, §7); we build on vLLM's P/D support with the same design.")
table(s, 0.55, 1.75, 12.23,
      [["Choice", "Value in DistServe", "Justified?"],
       ["Testbed", "4 nodes × 8 A100-80GB, 25 Gbps (§6.1)", "Partly: their cluster; the slow link is why Algorithm 2 is used"],
       ["Models", "OPT-13B / 66B / 175B (§6.1)", "Yes: widely used; multi-head attention stresses KV transfer"],
       ["Workloads", "ShareGPT, HumanEval, LongBench (§6.1)", "Yes: three applications with different length profiles"],
       ["Input length", "capped at 2,048 tokens (§6.1)", "Yes, but a limit: OPT has only 2,048 positions → long prompts untested"],
       ["Latency targets (SLOs)", "e.g. 13B chatbot: TTFT 0.25 s, TPOT 0.1 s (Table 1)", "Partly: set \"empirically\""],
       ["Arrivals", "Poisson (§6.1)", "Yes: datasets have no timestamps"],
       ["Fault tolerance", "not implemented (§4.3)", "Stated as future work → **our gap**"]],
      [2.4, 4.6, 5.23], size=13, row_h=0.5, bold_col0=True)
takeaway(s, 5.95, "What this means for us:", "DistServe \"struggles or even fails\" with one or few GPUs (§7), so we do not "
         "run its code; we build on vLLM's prefill/decode support, which follows the same design.", size=14)
source(s, 6.75, "Zhong et al., OSDI 2024 (arXiv v3 section numbers).")

# ================================================================ 9. the gap in its own words
s = new_slide("DistServe leaves fault tolerance as future work, and today's systems throw away the copy that could save a "
              "request", D, kicker="RESEARCH GAP",
              notes="Read the quote. Then what vLLM does today. Then the observation that under Algorithm 2 the copy is on "
                    "the same node, so machine-aware placement is needed.")
box(s, 0.55, 1.8, 12.23, 1.35,
    ["“… a fault in a single decoding instance mapped to multiple prefill instances could potentially cripple the "
     "entire service and cluster. We leave both [preemption and fault tolerance] as future work.” (DistServe, §4.3)"],
    fill=LGRAY, line=MGRAY, size=16, bold_first=False, align=PP_ALIGN.LEFT)
for i, (t, body, col) in enumerate([
        ("vLLM today", "Prefill holds the KV only until decode collects it (lease, 30 s default). On a failed KV load: "
                       "**fail** the request or **recompute** it.", BLUE),
        ("Other papers", "GhostServe (MLSys '26): fault tolerance for prefill/decode workers \"remains an open "
                         "question\" (§8). RaidServe (MLSys '26): one server only.", BLUE),
        ("Our observation", "Under DistServe's Algorithm 2 the prefill copy is on the **same node** as decode: one "
                            "machine failure loses both → backups must be machine-aware.", ORANGE)]):
    box(s, 0.55 + i * 4.13, 3.4, 3.97, 2.5, [t, body], fill=WHITE, line=col, size=14, align=PP_ALIGN.LEFT,
        anchor=MSO_ANCHOR.TOP)
takeaway(s, 6.1, "Gap:", "no peer-reviewed system we found makes the KV state of disaggregated serving recoverable "
         "across machines (searched 12 and 20 Oct 2026).", size=14)
source(s, 6.75, "DistServe §4.2, §4.3; vLLM disaggregated-serving guide (Sep 2026); GhostServe §8; RaidServe (MLSys 2026).")

# ================================================================ 10. related work table
s = new_slide("Closest work protects KV state inside one server or without the split; none reuses the prefill-side copy",
              D, kicker="RELATED WORK",
              notes="Walk the table row by row. DéjàVu has both disaggregation and replication, but evaluates fault "
                    "tolerance only without disaggregation (§5.2.3). Preprints labelled.")
table(s, 0.55, 1.75, 12.23,
      [["System", "Venue", "Setting", "Fault tolerance with P/D split?", "Where the backup lives", "Survives a machine loss?"],
       ["DistServe", "OSDI '24", "P/D across nodes", "No (future work, §4.3)", "none", "—"],
       ["DéjàVu", "ICML '24", "pipeline-parallel; P/D for bubbles", "Not evaluated (FT tested without P/D, §5.2.3)",
        "next pipeline stage (ring)", "Yes, if next stage is on another machine"],
       ["GhostServe", "MLSys '26", "one server, tensor-parallel", "No (open question, §8)", "erasure-coded parity in host memory",
        "No (one server)"],
       ["RaidServe", "MLSys '26", "one 8×H100 server", "No", "other GPUs of the same server", "No (one server)"],
       ["LUMEN", "preprint", "multi-worker", "No", "a lightly loaded other worker", "Not guaranteed (same machine allowed)"],
       ["**Ours**", "—", "P/D across machines", "**Yes (goal)**", "**prefill-side host memory / other machine, 8-bit**",
        "**Yes (machine-aware)**"]],
      [1.55, 1.2, 2.3, 2.6, 2.4, 2.18], size=12.5, row_h=0.6, bold_col0=False)
text(s, 0.55, 6.1, 12.23, 0.6, "Also screened (2026 preprints, labelled as such): KevlarFlow, EEP and TARRAGON (MoE "
     "expert-parallel fault tolerance). None keeps the prefill-side KV as a backup for decode failures.", size=13, color=GRAY)
source(s, 6.75, "Each row from the paper's own text (sections given). LUMEN arXiv 2606.17787 is related work only.")

# ================================================================ 11. proposed idea
s = new_slide("Our idea: keep the prefill-side copy after the hand-off and restore from it when decode fails", D,
              kicker="PROPOSED IDEA",
              notes="Steps 1-4 on the figure. Equation: baseline recomputes n+g tokens; ours loads n and recomputes only g.")
picture(s, "figures/2026-10-20_design_pd_backup.png", 0.55, 1.7, w=7.6)
text(s, 8.45, 1.8, 4.35, 4.3,
     ["- **Keep:** after decode pulls the KV, copy it to prefill host memory instead of freeing it (≈21 ms for 470 MB "
      "at the 22 GB/s we measured).",
      "- **Restore:** a replacement decode instance loads the prompt KV and recomputes only tokens generated after "
      "the hand-off.",
      "- **Evict:** when the request ends, or oldest first under memory pressure."],
     size=14.5, space=8)
box(s, 0.55, 5.6, 12.23, 0.85,
    ["T_{baseline} = T_{rec}(n + g)          T_{ours} = T_{load}(n) + T_{rec}(g)",
     "n = prompt tokens, g = tokens generated before the failure; usually g ≪ n for long prompts"],
    fill=LGRAY, line=MGRAY, size=15)
source(s, 6.75, "Fig.: figures/2026-10-20_design_pd_backup.png (scripted). Copy speed: lab probe, 12 Oct (pinned memory).")

# ================================================================ 12. three additions
s = new_slide("Three additions make the idea work across machines and on slow networks", D,
              kicker="PROPOSED IDEA  ·  NOVELTY",
              notes="1: placement. 2: our main new piece (D-11): compressed backups + load-and-recompute restore, motivated "
                    "by our 1 Gbps measurement. 3: measure DistServe's fault propagation; containment if it shows up.")
adds = [("1. Machine-aware placement",
         ["If prefill and decode share a machine, send the backup to the least-loaded worker on **another** machine "
          "(like HDFS rack-aware replicas).",
          "Evaluated: simulation (slide 16)."]),
        ("2. 8-bit backups + load-and-recompute restore",
         ["Store the backup in 8 bits: half the bytes to send. Check output quality after recovery; 4-bit only if it "
          "passes (Qwen2.5-7B fails at 4-bit in a 2026 preprint).",
          "Restore: GPU recomputes the first s tokens while the network brings the KV of the rest; choose s to "
          "finish soonest.",
          "Builds on CacheGen (SIGCOMM '24) and Cake (ICML '25), which do this for cache reuse, not failures."]),
        ("3. Measure fault propagation",
         ["DistServe warns one decode failure can hurt its prefill instances. Hypothesis: held KV (up to the 30 s "
          "lease) fills prefill memory.",
          "Measure latency of requests **not** on the failed instance; if it rises, move held KV to host memory at "
          "once, where it becomes the backup."])]
for i, (t, body) in enumerate(adds):
    x = 0.55 + i * 4.13
    box(s, x, 1.75, 3.97, 4.35, [""], fill=WHITE, line=ORANGE if i == 1 else MGRAY, width=1.6 if i == 1 else 1.25)
    text(s, x + 0.12, 1.85, 3.75, 0.7, t, size=15.5, color=NAVY, bold=True)
    text(s, x + 0.12, 2.6, 3.75, 3.5, ["- " + b for b in body], size=13, space=6)
text(s, 0.55, 6.2, 12.23, 0.45, "s_{opt} minimises  max( T_{rec}(s), (n − s) × bytes per token / (c × B) ),  c = compression "
     "ratio, B = network bandwidth", size=13.5, color=GRAY)
source(s, 6.75, "CacheGen: Liu et al., SIGCOMM 2024. Cake: Jin et al., ICML 2025. SpectrumKV (preprint, 2026). HCache "
       "(EuroSys '25) rejected: works only for multi-head attention; our GQA models make it worse.")

# ================================================================ 13. setup with reasons
s = new_slide("Every choice in our setup has a stated reason", B, kicker="EXPERIMENTAL SETUP",
              notes="Answer 'why' for each row before sir asks. Hardware is what is allotted to us.")
table(s, 0.55, 1.75, 12.23,
      [["Choice", "Value", "Why"],
       ["Hardware", "1 lab PC: RTX A4000 16 GB, i9-12900K, 1 Gbps Ethernet, WSL2", "The GPU allotted to us (Mon–Fri 3–5 PM)"],
       ["Software", "vLLM 0.31.0, PyTorch 2.13.0", "Widely used engine with prefill/decode support"],
       ["Model", "Qwen2.5-1.5B-Instruct (0.5B, 3B for sweeps)", "0.5B recompute is too cheap to show the effect; 1.5B "
                                                               "fits twice on 16 GB; uses GQA like modern models"],
       ["Workers", "2 per GPU, 40% memory each, max 64 running requests", "One can be killed while the other serves; "
                                                                         "without the cap, output almost stopped at 32 req/s"],
       ["Load", "Poisson, 5 / 10 / 16 requests/s", "≈ 25 / 50 / 75% of measured capacity (20–24 req/s); "
                                                   "Poisson as in DistServe (no timestamps)"],
       ["Prompts", "ShareGPT first turn (≤ 4,000 chars), 128 output tokens", "Standard chat workload (also in DistServe); "
                                                                             "fixed output keeps runs comparable"],
       ["Prompt lengths", "512 → 16,384 tokens (restore test)", "Shows the trend; DistServe stopped at 2,048 (OPT limit)"],
       ["Repeats", "3–5 seeds, mean ± 95% CI (t-distribution)", "One run can mislead"]],
      [1.8, 4.9, 5.53], size=12.5, row_h=0.53, bold_col0=True)
source(s, 6.75, "Hardware probe 12 Oct 2026 (results/lab/hw_CSELAB11-36_2026-10-12.*); settings: docs/DECISIONS.md D-09.")

# ================================================================ 14. crash baseline
s = new_slide(f"Without backups, a crash stalls the interrupted requests ({float(K10['stall_mean']):.2f}–"
              f"{float(K16['stall_mean']):.2f} s) and the worker needs ~{float(K10['reload_s']):.1f} s to return",
              B, kicker="FIRST RESULTS  ·  LAB",
              notes="Two vLLM workers on one GPU, kill one at 60 s, resend its requests as prompt + text so far. "
                    "Honest point: on one shared GPU the survivor gets faster; in a real cluster it would get more load.")


def ci(m, c, key, nd=2, unit=" s"):
    return f"{float(m[key]):.{nd}f} ± {float(c[key]):.{nd}f}{unit}"


table(s, 0.55, 1.8, 5.6,
      [["mean ± 95% CI", "10 req/s (5 runs)", "16 req/s (3 runs)"],
       ["Requests interrupted", ci(K10, K10CI, "n_interrupted", 1, ""), ci(K16, K16CI, "n_interrupted", 1, "")],
       ["Stall, mean", ci(K10, K10CI, "stall_mean"), ci(K16, K16CI, "stall_mean")],
       ["Stall, worst request", ci(K10, K10CI, "stall_max"), ci(K16, K16CI, "stall_max")],
       ["Crash noticed after", ci(K10, K10CI, "detect_s", 3), ci(K16, K16CI, "detect_s", 3)],
       ["Worker reload", ci(K10, K10CI, "reload_s", 1), ci(K16, K16CI, "reload_s", 1)]],
      [1.9, 1.85, 1.85], size=12.5, row_h=0.5, bold_col0=True)
text(s, 0.55, 5.0, 5.6, 1.5,
     ["- Interrupted requests recompute their whole KV cache on the survivor.",
      "- **Limitation:** both workers share one GPU, so the survivor got faster; with one GPU per worker it would "
      "get extra load. This baseline understates the cost."], size=13.5, space=6)
picture(s, "figures/2026-10-05_kill_w1_r10_timeline.png", 6.5, 1.7, w=6.3)
source(s, 6.75, "results/lab/2026-10-05_kill_w1_r{10,16}_summary.csv; Qwen2.5-1.5B, Poisson load, kill at 60 s, restart after 5 s.")

# ================================================================ 15. restore vs recompute
r15 = RVR["1.5b"][16384]
s = new_slide(f"Restoring a lost KV cache from a copy is {float(RVR['0.5b'][512]['speedup']):.0f}–"
              f"{float(RVR['3b'][16384]['speedup']):.0f}× faster than recomputing it, more for longer prompts and bigger models",
              B, kicker="FIRST RESULTS  ·  LAB",
              notes="Left: 1.5B, recompute grows with length, restore stays near the 20-30 ms floor. Right: speedup per model. "
                    "Restore uses vLLM's KV offloading (same CPU-to-GPU copy) as a stand-in for our backup.")
picture(s, "figures/2026-10-05_rvr2_restore_vs_recompute.png", 0.75, 1.65, w=11.8)
takeaway(s, 6.6, "1.5B at 16,384 tokens:", f"recompute {float(r15['recompute_ms']):,.0f} ms vs restore "
         f"{float(r15['cpu_restore_ms']):.0f} ms ({float(r15['speedup']):.1f}×). Mean of 3 runs, 10 prompts each.", size=13)

# ================================================================ 16. simulation + network
s = new_slide("Only machine-aware placement survives a machine crash, and on our 1 Gbps network a full copy loses to "
              "recompute", B, kicker="FIRST RESULTS  ·  SIMULATION AND NETWORK",
              notes="Left: 64 GPUs, one machine crashes. Right: calculated copy time vs link speed; 1 Gbps is below "
                    "break-even, which is why we add 8-bit backups and load-and-recompute restore.")
picture(s, "figures/fig2_single_machine_vs_k.png", 0.55, 1.65, w=6.0)
picture(s, "figures/2026-10-20_network_breakeven.png", 6.75, 1.65, w=6.05)
bmin = KV_BPT["1.5b"] * 16384 * 8 / 1e9 / (float(r15["recompute_ms"]) / 1000)
text(s, 0.55, 5.5, 6.0, 1.2,
     [f"- One 8-GPU machine fails: fixed neighbour loses {sim_lost(8, 'fixed_neighbor'):.1f}%, least-loaded "
      f"{sim_lost(8, 'least_loaded'):.1f}%, **machine-aware {sim_lost(8, 'machine_aware'):.1f}%** of backups "
      "(400 trials)."], size=13.5)
text(s, 6.75, 5.5, 6.05, 1.2,
     [f"- Break-even for 1.5B at 16K tokens: **{bmin:.2f} Gbps** (KV size ÷ measured recompute time). Network "
      "curves are calculated, not measured."], size=13.5)
source(s, 6.75, "results/sim/2026-10-05_placement_sweep.csv; results/lab/2026-10-05_rvr2_*_summary.csv; lab NIC 1 Gbps (probe, 12 Oct).")

# ================================================================ 17. plan
s = new_slide("Plan to the final report (28 Nov): first real P/D failure results by 1 November", D, kicker="PLAN",
              notes="Weekly plan, two decision dates with fallbacks, and what we need from the lab.")
table(s, 0.55, 1.75, 8.1,
      [["Week", "Work"],
       ["22–25 Oct", "Prefill and decode as two vLLM instances on our GPU; KV hand-off working"],
       ["26 Oct–1 Nov", "Kill decode: fail / recompute vs restore from prefill copy; measure fault propagation"],
       ["2–8 Nov", "8-bit backups + quality check; 2nd PC: backup across machines, machine failure"],
       ["9–15 Nov", "Load-and-recompute restore, decision rule; timing simulator (1 / 10 / 25 Gbps)"],
       ["16–22 Nov", "Final runs, ≥ 3 seeds, 95% CIs; experiments frozen 22 Nov"],
       ["23–28 Nov", "Final report and slides"]],
      [1.8, 6.3], size=13, row_h=0.56, bold_col0=True)
text(s, 9.0, 1.75, 3.8, 0.35, "Decision points", size=15, color=NAVY, bold=True)
text(s, 9.0, 2.12, 3.8, 1.9,
     ["- **28 Oct:** KV connector works on WSL? If not: vLLM's built-in storage connector.",
      "- **6 Nov:** 2nd PC + networking? If not: machine failures in the calibrated simulator."], size=13, space=6)
text(s, 9.0, 4.1, 3.8, 0.35, "We request", size=15, color=NAVY, bold=True)
text(s, 9.0, 4.47, 3.8, 1.7,
     ["- 2–3 lab GPU PCs in the same slot (same A4000 is enough).",
      "- A test port between them; extra GPU hours if possible."], size=13, space=6)
takeaway(s, 6.15, "Team:", "Devansh – prototype and failure experiments · Anamika – timing simulator, related work, report "
         "· Abhinav – fundamentals sheet, statistics and figures, slides.", size=13.5)

# ================================================================ 18. references
s = new_slide("References", D, notes="Point to it; do not read it. Thank sir and invite questions.")
refs = ["[1] Y. Zhong et al., \"DistServe: Disaggregating prefill and decoding for goodput-optimized LLM serving,\" OSDI 2024.",
        "[2] W. Kwon et al., \"Efficient memory management for LLM serving with PagedAttention,\" SOSP 2023.",
        "[3] A. Agrawal et al., \"Taming throughput-latency tradeoff in LLM inference with Sarathi-Serve,\" OSDI 2024.",
        "[4] P. Patel et al., \"Splitwise: Efficient generative LLM inference using phase splitting,\" ISCA 2024.",
        "[5] R. Qin et al., \"Mooncake: Trading more storage for less computation, a KVCache-centric architecture for serving LLM chatbot,\" FAST 2025.",
        "[6] F. Strati et al., \"DéjàVu: KV-cache streaming for fast, fault-tolerant generative LLM serving,\" ICML 2024.",
        "[7] S. Jayakody et al., \"GhostServe: A lightweight checkpointing system in the shadow for fault-tolerant LLM serving,\" MLSys 2026.",
        "[8] Z. Xu et al., \"RaidServe: High-performance resilient serving,\" MLSys 2026.",
        "[9] Y. Liu et al., \"CacheGen: KV cache compression and streaming for fast LLM serving,\" SIGCOMM 2024.",
        "[10] S. Jin et al., \"Compute or load KV cache? Why not both?,\" ICML 2025.",
        "[11] B. Sun et al., \"Llumnix: Dynamic scheduling for large language model serving,\" OSDI 2024.",
        "[12] K. Shvachko et al., \"The Hadoop distributed file system,\" MSST 2010.",
        "[13] Z. Cao et al., \"LUMEN: Coordinated failure recovery for distributed LLM serving,\" arXiv 2606.17787 (preprint).",
        "[14] vLLM Project, \"Taking vLLM apart: A practical guide to disaggregated serving,\" vLLM blog, Sep 2026."]
text(s, 0.55, 1.75, 12.23, 4.6, refs, size=12.5, space=3)
takeaway(s, 6.3, "Thank you.", "Full details, all sources and the numbers behind every figure are in our mid-term report.", size=14)

prs.save(OUT)
print("wrote", OUT, "|", len(prs.slides), "slides")
