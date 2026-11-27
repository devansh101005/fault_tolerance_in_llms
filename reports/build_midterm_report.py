"""
build_midterm_report.py -- builds the CSD493 mid-term report (Word) in the format given on
Blackboard (Instructions/Report Format_midterm.docx + sample PDF).

  python reports/make_report_figures.py      # first: the two new figures
  python reports/build_midterm_report.py     # -> reports/FTLLMServing_Archit.docx

Rules followed (from the format sheet): front page + declaration (all members), abstract,
chapters (Introduction, Related Work, work done, initial results, timeline, limitations),
equations numbered (chapter.n), figure titles BELOW figures, table titles ABOVE tables, both
referred to in the text first, references in order of first appearance in IEEE style, page
numbers at the bottom centre.

Every number in the results chapters is read from results/ files by this script (no typing of
numbers by hand). Numbers quoted from papers name the paper and section.
"""

import argparse
import csv
import os
import re

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "reports", "FTLLMServing_Archit.docx")
# --sign: signed copy for submission (signature images live in the git-ignored reports/private/)
SIGNED_OUT = os.path.join(ROOT, "reports", "submit", "FTLLMServing_Archit.docx")
SIG_DIR = os.path.join(ROOT, "reports", "private")
SIGN = {"on": False, "date": ""}
SIG_FILE = {"Devansh Pandey": "sig_devansh.png", "Anamika Pal": "sig_anamika.png", "Abhinav Bachchas": "sig_abhinav.png"}
FONT = "Times New Roman"

# ----------------------------------------------------------------------------------------------
# results (read from files, never typed)
# ----------------------------------------------------------------------------------------------


def read_csv(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def summary_mean_ci(rel):
    rows = read_csv(rel)
    mean = next(r for r in rows if r["run_id"] == "mean")
    ci = next(r for r in rows if r["run_id"] == "ci95")
    runs = [r for r in rows if r["run_id"] not in ("mean", "ci95")]
    return mean, ci, runs


K10, K10CI, K10RUNS = summary_mean_ci("results/lab/2026-10-05_kill_w1_r10_summary.csv")
K16, K16CI, K16RUNS = summary_mean_ci("results/lab/2026-10-05_kill_w1_r16_summary.csv")
N_KILL_REQ = sum(int(r["n_requests"]) for r in K10RUNS + K16RUNS)
N_KILL_OK = sum(int(r["n_ok"]) for r in K10RUNS + K16RUNS)
RVR = {m: {int(r["length"]): r for r in read_csv(f"results/lab/2026-10-05_rvr2_{m}_summary.csv")}
       for m in ("0.5b", "1.5b", "3b")}
SIM = read_csv("results/sim/2026-10-05_placement_sweep.csv")

# KV bytes per token = 2 x layers x KV heads x head dim x 2 bytes (FP16), from the model configs
MODEL_CFG = {"0.5b": (24, 2, 64), "1.5b": (28, 2, 128), "3b": (36, 2, 128)}
KV_BPT = {m: 2 * L * h * d * 2 for m, (L, h, d) in MODEL_CFG.items()}


def sim_row(k, mode, failures, policy):
    for r in SIM:
        if (r["workers_per_machine"], r["failure_mode"], r["failures"], r["policy"]) == (
                str(k), mode, str(failures), policy):
            return r
    raise KeyError((k, mode, failures, policy))


def pct(x):
    return f"{100 * float(x):.1f}%"


def f2(x):
    return f"{float(x):.2f}"


# ----------------------------------------------------------------------------------------------
# references: numbered in order of first citation (IEEE)
# ----------------------------------------------------------------------------------------------

REFS = {
    "vaswani": 'A. Vaswani, N. Shazeer, N. Parmar, J. Uszkoreit, L. Jones, A. N. Gomez, Ł. Kaiser, and I. Polosukhin, '
               '"Attention is all you need," in Advances in Neural Information Processing Systems (NeurIPS), 2017.',
    "gqa": 'J. Ainslie, J. Lee-Thorp, M. de Jong, Y. Zemlyanskiy, F. Lebrón, and S. Sanghai, "GQA: Training generalized '
           'multi-query transformer models from multi-head checkpoints," in Proc. Conf. Empirical Methods in Natural '
           'Language Processing (EMNLP), 2023.',
    "vllm": 'W. Kwon, Z. Li, S. Zhuang, Y. Sheng, L. Zheng, C. H. Yu, J. E. Gonzalez, H. Zhang, and I. Stoica, "Efficient '
            'memory management for large language model serving with PagedAttention," in Proc. 29th ACM Symp. '
            'Operating Systems Principles (SOSP), 2023.',
    "distserve": 'Y. Zhong, S. Liu, J. Chen, J. Hu, Y. Zhu, X. Liu, X. Jin, and H. Zhang, "DistServe: Disaggregating '
                 'prefill and decoding for goodput-optimized large language model serving," in Proc. 18th USENIX Symp. '
                 'Operating Systems Design and Implementation (OSDI), 2024. (arXiv:2401.09670)',
    "sarathi": 'A. Agrawal, N. Kedia, A. Panwar, J. Mohan, N. Kwatra, B. S. Gulavani, A. Tumanov, and R. Ramjee, "Taming '
               'throughput-latency tradeoff in LLM inference with Sarathi-Serve," in Proc. 18th USENIX Symp. Operating '
               'Systems Design and Implementation (OSDI), 2024.',
    "splitwise": 'P. Patel, E. Choukse, C. Zhang, A. Shah, Í. Goiri, S. Maleki, and R. Bianchini, "Splitwise: Efficient '
                 'generative LLM inference using phase splitting," in Proc. 51st ACM/IEEE Int. Symp. Computer '
                 'Architecture (ISCA), 2024.',
    "mooncake": 'R. Qin et al., "Mooncake: Trading more storage for less computation — A KVCache-centric architecture '
                'for serving LLM chatbot," in Proc. 23rd USENIX Conf. File and Storage Technologies (FAST), 2025.',
    "vllmguide": 'vLLM Project, "Taking vLLM apart: A practical guide to disaggregated serving," vLLM Blog, Sep. 29, '
                 '2026. [Online]. Available: https://vllm.ai/blog/2026-09-29-disaggregated-serving-guide. '
                 '[Accessed: 20-Oct-2026].',
    "dejavu": 'F. Strati, S. McAllister, A. Phanishayee, J. Tarnawski, and A. Klimovic, "DéjàVu: KV-cache streaming for '
              'fast, fault-tolerant generative LLM serving," in Proc. 41st Int. Conf. Machine Learning (ICML), 2024.',
    "ghostserve": 'S. Jayakody, Y. Zhao, C. D. Nehate, and J. Wang, "GhostServe: A lightweight checkpointing system in '
                  'the shadow for fault-tolerant LLM serving," in Proc. Machine Learning and Systems (MLSys), 2026.',
    "raidserve": 'Z. Xu, Z. Xie, S. Gandhi, and C. Kozyrakis, "RaidServe: High-performance resilient serving," in Proc. '
                 'Machine Learning and Systems (MLSys), 2026. (arXiv:2511.14116, titled "FailSafe")',
    "lumen": 'Z. Cao, P. P. C. Lee et al., "LUMEN: Coordinated failure recovery for distributed LLM serving," arXiv '
             'preprint arXiv:2606.17787, 2026.',
    "kevlarflow": 'S. Qian, K. Liu, P. C. Sruthi, L. Tan, and Y. Zhang, "Towards resiliency in large language model '
                  'serving with KevlarFlow," arXiv preprint arXiv:2601.22438, 2026.',
    "anchortp": 'W. Xu et al., "AnchorTP: Resilient LLM inference with state-preserving elastic tensor parallelism," '
                'in Proc. Design, Automation and Test in Europe Conf. (DATE), 2026. (arXiv:2511.11617)',
    "eep": 'X. Sun, S. Chen, P. Ma et al., "Surviving partial rank failures in wide expert-parallel MoE inference," arXiv '
           'preprint arXiv:2605.10670, 2026.',
    "tarragon": 'S. Zhang, A. Tam, M. Lee et al., "Making MoE-based LLM inference resilient with Tarragon," arXiv '
                'preprint arXiv:2601.01310, 2026.',
    "cachegen": 'Y. Liu et al., "CacheGen: KV cache compression and streaming for fast large language model serving," '
                'in Proc. ACM SIGCOMM, 2024.',
    "cake": 'S. Jin, X. Liu, Q. Zhang, and Z. M. Mao, "Compute or load KV cache? Why not both?," in Proc. 42nd Int. Conf. '
            'Machine Learning (ICML), 2025.',
    "hcache": 'S. Gao, Y. Chen, and J. Shu, "Fast state restoration in LLM serving with HCache," in Proc. 20th European '
              'Conf. Computer Systems (EuroSys), 2025.',
    "spectrumkv": 'P. Yang, "SpectrumKV: Per-token mixed-precision KV cache transfer for prefill-decode disaggregated '
                  'LLM serving," arXiv preprint arXiv:2606.08635, 2026.',
    "hdfs": 'K. Shvachko, H. Kuang, S. Radia, and R. Chansler, "The Hadoop distributed file system," in Proc. IEEE 26th '
            'Symp. Mass Storage Systems and Technologies (MSST), 2010.',
    "pr12723": 'vLLM Project, "[Bugfix] Fix disagg hang caused by the prefill and decode communication issues," GitHub '
               'pull request #12723, merged Feb. 8, 2025. [Online]. Available: '
               'https://github.com/vllm-project/vllm/pull/12723. [Accessed: 20-Oct-2026].',
    "qwen": 'A. Yang et al. (Qwen Team), "Qwen2.5 technical report," arXiv preprint arXiv:2412.15115, 2024.',
    "sharegpt": 'anon8231489123, "ShareGPT_Vicuna_unfiltered" (file ShareGPT_V3_unfiltered_cleaned_split.json), '
                'Hugging Face dataset. [Online]. Available: https://huggingface.co/datasets/anon8231489123/'
                'ShareGPT_Vicuna_unfiltered. [Accessed: 05-Oct-2026].',
}
ORDER = []


def cite(*keys):
    nums = []
    for k in keys:
        if k not in REFS:
            raise KeyError(k)
        if k not in ORDER:
            ORDER.append(k)
        nums.append(ORDER.index(k) + 1)
    return "[" + ", ".join(str(n) for n in nums) + "]"


# ----------------------------------------------------------------------------------------------
# document helpers
# ----------------------------------------------------------------------------------------------

doc = Document()


def set_font(run_or_style, size=None, bold=None, italic=None, color=None):
    f = run_or_style.font
    f.name = FONT
    rpr = run_or_style.element.get_or_add_rPr() if hasattr(run_or_style.element, "get_or_add_rPr") \
        else run_or_style.element.rPr
    if rpr is not None:
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(a), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rfonts.get(qn(a)) is not None:
                del rfonts.attrib[qn(a)]
    if size:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if color is not None:
        f.color.rgb = color


def setup_styles():
    normal = doc.styles["Normal"]
    set_font(normal, 12)
    normal.paragraph_format.line_spacing = 1.4
    normal.paragraph_format.space_after = Pt(6)
    for name, size, before, after in [("Heading 1", 16, 18, 8), ("Heading 2", 13, 12, 6), ("Heading 3", 12, 8, 4)]:
        st = doc.styles[name]
        set_font(st, size, bold=True, italic=False, color=RGBColor(0, 0, 0))
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.line_spacing = 1.15
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(2.54))


TEXT_W = 21.0 - 2 * 2.54  # cm


def add_runs(p, text, size=None, base_bold=False, base_italic=False):
    """Text with **bold**, *italic* and X_{sub} (subscript) markup."""
    for part in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|_\{[^}]+\})", text):
        if not part:
            continue
        bold, italic, sub = base_bold, base_italic, False
        if part.startswith("**"):
            part, bold = part[2:-2], True
        elif part.startswith("*"):
            part, italic = part[1:-1], True
        elif part.startswith("_{"):
            part, sub = part[2:-1], True
        r = p.add_run(part)
        set_font(r, size, bold=bold, italic=italic)
        if sub:
            r.font.subscript = True
    return p


def para(text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, size=None, indent_first=True, space_after=6, **kw):
    p = doc.add_paragraph()
    p.alignment = align
    if indent_first:
        p.paragraph_format.first_line_indent = Cm(0.6)
    p.paragraph_format.space_after = Pt(space_after)
    add_runs(p, text, size, **kw)
    return p


def center(text, size, bold=False, italic=False, space_after=6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.1
    r = p.add_run(text)
    set_font(r, size, bold=bold, italic=italic)
    return p


def bullets(items, numbered=False):
    for i, t in enumerate(items, 1):
        p = doc.add_paragraph(style="List Number" if numbered else "List Bullet")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.space_after = Pt(3)
        add_runs(p, t)


def numbered(items):
    """Numbered list written as plain paragraphs (starts at 1 every time, unlike Word's List Number)."""
    for i, t in enumerate(items, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.6)
        p.paragraph_format.space_after = Pt(4)
        add_runs(p, f"{i}.  {t}")


CH = [0]
SEC = [0]
COUNT = {"eq": 0, "fig": 0, "tab": 0}


def chapter(title):
    CH[0] += 1
    SEC[0] = 0
    for k in COUNT:
        COUNT[k] = 0
    h = doc.add_heading(f"{CH[0]}  {title}", level=1)
    return h


def section(title):
    SEC[0] += 1
    doc.add_heading(f"{CH[0]}.{SEC[0]}  {title}", level=2)


def subsection(title):
    doc.add_heading(title, level=3)


def next_label(kind):
    COUNT[kind] += 1
    return f"{CH[0]}.{COUNT[kind]}"


def equation(text):
    """Centred equation, number (chapter.n) at the right margin. Returns the label."""
    label = next_label("eq")
    p = doc.add_paragraph()
    ts = p.paragraph_format.tab_stops
    ts.add_tab_stop(Cm(TEXT_W / 2), WD_TAB_ALIGNMENT.CENTER)
    ts.add_tab_stop(Cm(TEXT_W), WD_TAB_ALIGNMENT.RIGHT)
    add_runs(p, "\t" + text + "\t" + f"({label})", size=12)
    return label


def peek(kind):
    """Label the NEXT figure/table/equation will get (so the text can refer to it first)."""
    return f"{CH[0]}.{COUNT[kind] + 1}"


def figure(path, caption, width_cm=15.0):
    label = next_label("fig")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(os.path.join(ROOT, path), width=Cm(width_cm))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(10)
    add_runs(c, f"**Fig. {label}:** {caption}", size=10)
    return label


def shade(cell, hex_fill):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tcpr.append(shd)


def table(rows, caption, widths_cm, font_size=9.5, header=True):
    label = next_label("tab")
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.keep_with_next = True
    c.paragraph_format.space_before = Pt(6)
    add_runs(c, f"**Table {label}:** {caption}", size=10)
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, row in enumerate(rows):
        # a row must never break across two pages
        trpr = t.rows[i]._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trpr.append(cant)
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Cm(widths_cm[j])
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
            cell.paragraphs[0].paragraph_format.line_spacing = 1.0
            # keep the whole table on one page
            cell.paragraphs[0].paragraph_format.keep_with_next = i < len(rows) - 1
            add_runs(cell.paragraphs[0], str(val), size=font_size, base_bold=(header and i == 0))
            if header and i == 0:
                shade(cell, "E2E8F0")
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return label


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_page_number_footer(section_):
    section_.footer.is_linked_to_previous = False
    p = section_.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), tag)
            run._r.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = text
            run._r.append(it)
    set_font(run, 11)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:start"), "1")
    section_._sectPr.append(pg)


# ----------------------------------------------------------------------------------------------
# content
# ----------------------------------------------------------------------------------------------

TITLE = "Fault-Tolerant Prefill/Decode-Disaggregated LLM Serving: Reusing the Prefill-Side KV Cache as a Backup"
STUDENTS = [("Devansh Pandey", "2310110461"), ("Anamika Pal", "2310110037"), ("Abhinav Bachchas", "2310110383")]


def front_page():
    for _ in range(2):
        doc.add_paragraph()
    center(TITLE, 22, space_after=14)
    center("Project Report Submitted in Partial Fulfilment of the Requirements for the Degree of", 12, space_after=14)
    center("Bachelor of Technology", 20, bold=True, space_after=2)
    center("in", 16, bold=True, italic=True, space_after=2)
    center("Computer Science and Engineering", 20, bold=True, space_after=16)
    center("Submitted by", 15, italic=True, space_after=4)
    for i, (n, roll) in enumerate(STUDENTS, 1):
        center(f"Name of the Student{i}: {n} (Roll No. {roll})", 14, space_after=2)
    doc.add_paragraph()
    center("Under the Supervision of", 16, bold=True, italic=True, space_after=4)
    center("Dr. Archit Somani", 16, bold=True, space_after=2)
    center("Assistant Professor, Department of Computer Science and Engineering", 14, bold=True, space_after=14)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(os.path.join(ROOT, "reports", "assets", "snu_logo.jpeg"), width=Cm(4.2))
    center("Shiv Nadar University, Delhi NCR", 13, bold=True, space_after=2)
    center("Department of Computer Science and Engineering", 13, bold=True, space_after=2)
    center("October, 2026", 13, space_after=0)


def declaration():
    center("Declaration", 14, bold=True, space_after=18)
    para("I/We declare that this written submission represents my ideas in my own words and where others' ideas or "
         "words have been included, I have adequately cited and referenced the original sources. I also declare that I "
         "have adhered to all principles of academic honesty and integrity and have not misrepresented or fabricated or "
         "falsified any idea/data/fact/source in my submission. I understand that any violation of the above will be "
         "cause for disciplinary action by the University and can also evoke penal action from the sources which have "
         "thus not been properly cited or from whom proper permission has not been taken when needed.")
    doc.add_paragraph()
    for n, roll in STUDENTS:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        add_runs(p, f"**Name of the Student:** {n} (Roll No. {roll})")
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(18)
        add_runs(p, "**Signature and Date:** ")
        if SIGN["on"]:
            signature(p, n)
            add_runs(p, f"   {SIGN['date']}")
        else:
            add_runs(p, "______________________________")


def abstract():
    r16 = RVR["1.5b"][16384]
    center("Abstract", 13, bold=True, space_after=8)
    para("Large language models (LLMs) are now often served with *prefill/decode disaggregation*, where one group of "
         "GPU instances processes the prompt (prefill) and passes the resulting key-value (KV) cache to another group "
         "that generates the answer (decode). DistServe (OSDI 2024), one of the first systems built in this way, does "
         "not handle failures and lists fault tolerance as future work. In current systems such as vLLM, if the KV "
         "cache of a request cannot be obtained, the request either fails or its whole prompt is processed again, even "
         "though the prefill instance held a full copy of the same KV cache a short time earlier.", size=11)
    para("This project studies fault tolerance for disaggregated serving across machines. The proposed approach keeps "
         "the prefill-side copy of the KV cache as a backup after the hand-off, restores a request from this copy "
         "instead of recomputing it, and places the copy so that it survives the failure of a whole machine. For slow "
         "networks, the backup is stored in 8-bit form, and a request is restored by loading part of its KV cache "
         "while the GPU recomputes the rest.", size=11)
    para(f"Initial results on a lab PC with one RTX A4000 GPU show that restoring a KV cache from CPU memory is "
         f"{float(RVR['0.5b'][512]['speedup']):.1f} to {float(RVR['3b'][16384]['speedup']):.1f} times faster than "
         f"recomputing it (Qwen2.5 models with 0.5B to 3B parameters, prompts of 512 to 16,384 tokens), and that a "
         f"crashed worker needs about {float(K10['reload_s']):.1f} s to reload. A simulation shows that machine-aware "
         f"placement loses no backups when one machine fails, whereas load-aware placement loses up to "
         f"{pct(sim_row(8, 'machine', 1, 'least_loaded')['lost_backup_mean'])}. We also found that the 1 Gbps lab "
         f"network is slower than the speed needed for a copy from another machine to be faster than recomputation, "
         f"which is why compressed backups and partial recomputation are planned for the rest of the semester.", size=11)


def ch1_introduction():
    chapter("Introduction: Background and Motivation")
    section("LLM inference, tokens and the KV cache")
    para(f"An LLM reads text as a sequence of *tokens* (words or word pieces); for example, \"The cat sat\" is three "
         f"tokens. In every attention layer, each token is turned into three vectors: a query *Q* (what this token is "
         f"looking for), a key *K* (how it can be found) and a value *V* (what it passes on) {cite('vaswani')}. To "
         f"generate the next token, its query is compared with the keys of all earlier tokens, and the resulting "
         f"scores weight their values. The keys and values of earlier tokens never change, so servers store them "
         f"instead of recomputing them at every step. This stored data is called the *KV cache*.")
    eq = peek("eq")
    para(f"Inference has two phases. *Prefill* processes the whole prompt at once and builds its KV cache; it is "
         f"limited by compute. *Decode* then produces one token per step, reading the whole KV cache each time; it is "
         f"limited by memory bandwidth. The KV cache size per token is given by Eq. ({eq}):", indent_first=True)
    equation("S_{token} = 2 × L × H_{kv} × d_{h} × b")
    m = "1.5b"
    L, h, d = MODEL_CFG[m]
    para(f"where *L* is the number of layers, H_{{kv}} the number of KV heads, d_{{h}} the head dimension, *b* the bytes "
         f"per value (2 for FP16) and the factor 2 counts K and V. For Qwen2.5-1.5B {cite('qwen')} (L = {L}, "
         f"H_{{kv}} = {h}, d_{{h}} = {d}), this is {KV_BPT[m]:,} bytes, about 28 KB per token, so a 16,384-token prompt "
         f"carries {KV_BPT[m] * 16384 / 1e6:.1f} MB of KV cache. Models with grouped-query attention (GQA) "
         f"{cite('gqa')} share KV heads, which keeps H_{{kv}} small. vLLM {cite('vllm')} stores the KV cache in "
         f"fixed-size blocks (PagedAttention), which makes it practical to copy and restore the cache block by block.")

    section("Prefill/decode disaggregation")
    para(f"When prefill and decode run on the same GPUs and are batched together, they interfere: adding one prefill "
         f"job to a batch of decoding requests slows both, and decode steps wait behind long prompts "
         f"{cite('distserve')} (§2.3). Chunked prefill {cite('sarathi')} reduces this interference but does not "
         f"remove it {cite('distserve')} (§2.3). DistServe {cite('distserve')} therefore places prefill and decode on "
         f"*different* instances, each with its own parallelism. After prefill, the decoding instance *pulls* the KV "
         f"cache from the prefill instance; DistServe uses the prefill GPU memory as a queuing buffer until decode "
         f"is ready (§4.3). The same split appears in Splitwise {cite('splitwise')}, runs in production in Mooncake "
         f"{cite('mooncake')}, and is supported by vLLM through KV connectors {cite('vllmguide')}. The cost of this "
         f"design is that the KV cache has to be moved between instances; DistServe estimates about 1.13 GB for one "
         f"512-token OPT-66B request {cite('distserve')} (§3.3).")

    section("Motivation: failures in disaggregated serving")
    para(f"GPUs, processes and whole machines can fail during serving. When a decode instance fails, the KV cache of "
         f"every request on it is lost. DistServe states that it \"does not implement advanced runtime policies like preemption "
         f"and fault tolerance\" and that \"a fault in a single decoding instance mapped to multiple prefill instances "
         f"could potentially cripple the entire service and cluster. We leave both as future work.\" "
         f"{cite('distserve')} (§4.3). In the disaggregated serving support of vLLM, the prefill side keeps the KV "
         f"blocks only until the decode side has collected them (a lease of 30 s by default), and when a KV transfer "
         f"fails, the request is either failed or its KV cache is recomputed {cite('vllmguide')}. This means that a "
         f"full copy of the prompt's KV cache is present on the prefill side at the time of the hand-off, but it is "
         f"freed before a later failure can make use of it.")
    para("Our measurements in Chapter 5 show that restoring a KV cache from a copy is much faster than recomputing it, "
         "and that the difference grows with the prompt length and the model size. This is the main motivation for "
         "this project.")

    section("Problem statement")
    para("**In prefill/decode-disaggregated LLM serving, a decode-instance or machine failure loses the KV cache of all "
         "in-flight requests, and the only recovery available today is to recompute it from scratch. We study how to "
         "make disaggregated serving tolerate such failures across machines by reusing the prefill-side KV copy as a "
         "backup, keeping it where it survives a machine failure, and restoring from it quickly even when the network "
         "between machines is slow.**", indent_first=False)

    section("Objectives")
    numbered([
        "**Failure cost:** Measure the cost of a failure on real hardware, such as the stall of interrupted requests, "
        "the reload time of a worker, and the time to restore a KV cache compared with recomputing it.",
        "**Backup from the prefill side:** Keep the prefill-side KV copy after the hand-off and use it to restore a "
        "request after a decode failure, so that only the tokens generated after the hand-off are recomputed.",
        "**Machine-aware placement:** Place backups so that they survive the failure of a whole machine.",
        "**Slow networks:** Make a backup on another machine useful even on a slow network, by storing it in 8-bit "
        "form and by restoring part of the KV cache from the copy while the GPU recomputes the rest.",
        "**Fault propagation:** Measure whether a decode failure also slows down the prefill instances, as DistServe "
        "warns, and limit this effect if it occurs.",
    ])
    section("Organisation of the report")
    para("Chapter 2 reviews related work and explains the choice of base paper. Chapter 3 presents the proposed "
         "approach. Chapter 4 describes the experimental setup, and Chapter 5 the initial results. Chapter 6 gives the "
         "plan after the mid-term, Chapter 7 the limitations, and Chapter 8 concludes.")


def ch2_related():
    chapter("Related Work")
    section("Disaggregated serving")
    para(f"DistServe {cite('distserve')} (OSDI 2024) disaggregates prefill and decode to maximise *goodput*, the "
         f"request rate served within both a time-to-first-token (TTFT) and a time-per-output-token (TPOT) target. A "
         f"central controller sends each request to the prefill instance with the shortest queue and then to the "
         f"least-loaded decoding instance (§4.3). Its placement algorithm has two versions: with fast cross-node links, "
         f"prefill and decode may be on any two nodes (Algorithm 1); with slow links, the prefill and decode segments "
         f"of the same pipeline stage are placed on the *same node* so that the KV transfer uses NVLink (Algorithm 2, "
         f"§4.2). It reports up to 7.4× more requests or 12.6× tighter SLOs than prior systems while keeping over 90% "
         f"of requests within latency targets (abstract). Splitwise {cite('splitwise')} splits the phases across "
         f"different hardware; Mooncake {cite('mooncake')} (FAST 2025) runs a disaggregated, KV-cache-centric design in "
         f"production and focuses on throughput under latency SLOs. These papers aim at serving performance; "
         f"recovering the KV state of in-flight requests after a failure is not their goal, and DistServe explicitly "
         f"leaves it as future work.")

    section("Fault tolerance in LLM serving")
    para(f"**DéjàVu** {cite('dejavu')} (ICML 2024) builds a library for streaming the KV cache and uses it for "
         f"prompt-token disaggregation (to reduce pipeline bubbles), microbatch swapping, and state replication for "
         f"fault tolerance. For fault tolerance, each pipeline worker *x* streams its KV cache to worker (*x*+1) mod "
         f"*N* (§4.2.3); after a failure, the replica is sent back and the controller restarts from the last "
         f"replicated step. However, its fault-tolerance experiment uses a pipeline in which \"each stage … does both "
         f"prompt processing and token generation\" (§5.2.3), so fault tolerance is not evaluated together with "
         f"disaggregation. The paper also does not keep the prompt-side KV cache after it is sent to the token "
         f"machines, and it does not compress the replicas.")
    para(f"**GhostServe** {cite('ghostserve')} (MLSys 2026) protects the KV cache with erasure-coded parity in host "
         f"memory instead of full replicas, inside one server with tensor parallelism; its §8 states that fault "
         f"tolerance for prefill and decode workers \"remains an open question\". **RaidServe** {cite('raidserve')} "
         f"(MLSys 2026) combines proactive KV backup with cyclic KV placement across the GPUs of one 8×H100 server. "
         f"Both systems protect the KV cache within one server.")
    para(f"Several other recent systems are related; papers available only on arXiv are marked as preprints. "
         f"LUMEN {cite('lumen')} (preprint) "
         f"places one KV checkpoint per request on a lightly loaded worker, excluding only the serving worker and not "
         f"its machine (§4.2). KevlarFlow {cite('kevlarflow')} (preprint) also studies resilient LLM serving. "
         f"AnchorTP {cite('anchortp')} (DATE 2026) keeps state across elastic tensor-parallel changes in one node. "
         f"For mixture-of-experts (MoE) models, EEP {cite('eep')} (preprint) survives expert-parallel rank failures "
         f"in a deployment that also uses prefill/decode instances, and TARRAGON {cite('tarragon')} (preprint) "
         f"checkpoints KV asynchronously to an external store and observes that decode-time failures dominate "
         f"recovery cost (§2.2). None of these systems keeps the prefill-side KV cache as a backup for decode failures.")

    section("KV-cache compression and fast restoration")
    para(f"CacheGen {cite('cachegen')} (SIGCOMM 2024) encodes the KV cache into a compact bitstream for network "
         f"loading and reduces its size by 3.5 to 4.3 times with negligible loss in quality. Cake {cite('cake')} (ICML 2025) "
         f"recomputes the KV cache from the start of a prompt while loading the stored KV cache from the end, until "
         f"the two meet; this reduces TTFT by 2.6 times on average. HCache {cite('hcache')} (EuroSys 2025) restores state from hidden "
         f"states, but supports only multi-head-attention models (§7); for GQA models such as Qwen2.5-1.5B the hidden "
         f"state per layer (1,536 values per token) is larger than the KV cache (512 values), so it is not useful in "
         f"our setting. All three systems are designed for reusing a cache across requests and not for recovery "
         f"after failures.")

    t21 = peek("tab")
    section("Summary and research gap")
    para(f"Table {t21} compares the closest systems. No peer-reviewed system we found provides recoverable KV state "
         f"for prefill/decode-disaggregated serving across machines, and none of them reuses the copy of the KV cache "
         f"that already exists on the prefill side. Our search (venue lists of OSDI 2026, ATC 2026, SOSP 2025 and ASPLOS 2026, "
         f"plus web searches on 12 and 20 Oct 2026) is recorded in the project repository. We therefore describe the "
         f"gap as not found in our search, and the search will be repeated before the final report.")
    table([
        ["System", "Venue", "Setting", "Fault tolerance with P/D split?", "Where the backup lives", "Survives loss of the serving machine?"],
        ["DistServe", "OSDI '24", "P/D across nodes", "No (future work, §4.3)", "none", "—"],
        ["DéjàVu", "ICML '24", "pipeline-parallel; P/D for bubbles", "Not evaluated (§5.2.3)", "next pipeline stage (ring)", "Yes, if the next stage is on another machine"],
        ["GhostServe", "MLSys '26", "one server, tensor-parallel", "No (open question, §8)", "parity in host memory", "No (single server)"],
        ["RaidServe", "MLSys '26", "one 8×H100 server", "No", "other GPUs of the server", "No (single server)"],
        ["LUMEN", "preprint", "multi-worker", "No", "a lightly loaded other worker", "Not guaranteed (same machine allowed)"],
        ["**This project**", "—", "P/D across machines", "**Yes (goal)**", "**prefill-side host memory / another machine, 8-bit**", "**Yes (machine-aware)**"],
    ], "Closest systems compared with this project (P/D = prefill/decode disaggregation)",
        [2.3, 1.6, 2.8, 2.9, 3.1, 3.2], font_size=9)

    section("Choice of base paper")
    t22 = peek("tab")
    para(f"We chose DistServe as the base paper because it is peer-reviewed at a top systems venue (OSDI 2024), widely "
         f"used (1,075 citations on Semantic Scholar, checked 12 Oct 2026), has public code (github.com/LLMServe/"
         f"DistServe, Apache-2.0), and names our problem as future work in its own text. Following our advisor's "
         f"guidance, we checked whether each of its setup choices is justified in the paper (Table {t22}).")
    table([
        ["Choice", "Value in DistServe", "Justified in the paper?"],
        ["Testbed", "4 nodes × 8 A100-80GB, 25 Gbps between nodes (§6.1)", "Partly: it is their cluster; the low bandwidth is why Algorithm 2 is used"],
        ["Models", "OPT-13B, 66B, 175B (§6.1)", "Yes: widely used; multi-head attention puts pressure on KV transfer"],
        ["Workloads", "ShareGPT, HumanEval, LongBench (§6.1)", "Yes: three applications with different length profiles"],
        ["Input length", "capped at 2,048 tokens (§6.1)", "Yes, but a limit: OPT supports only 2,048 positions"],
        ["SLOs", "e.g. chatbot 13B: TTFT 0.25 s, TPOT 0.1 s (Table 1)", "Partly: set \"empirically\""],
        ["Arrivals", "Poisson (§6.1)", "Yes: the datasets have no timestamps"],
        ["Few GPUs", "—", "§7: it \"struggles or even fails\" with only a few or one GPU"],
    ], "DistServe's evaluation choices and whether the paper justifies them", [2.6, 6.2, 7.0])
    para("This choice has two consequences for our project. First, we do not run DistServe's own code, which targets a "
         "32-GPU cluster and, by its own §7, struggles with few GPUs; we build on vLLM's disaggregated serving, which "
         "follows the same design (prefill instance, then KV transfer, then decode instance). Second, under "
         "DistServe's Algorithm 2 the prefill copy is on the *same* machine as the decode instance, so a machine "
         "failure loses both. For this reason, backup placement has to be machine-aware (Section 3.3).")


def ch3_approach():
    chapter("Proposed Approach")
    section("System and failure model")
    para(f"We consider a cluster of machines running prefill and decode instances, as in DistServe {cite('distserve')}. "
         f"A request is prefilled on one instance, its KV cache is pulled by a decode instance, and decoding continues "
         f"there. We study *fail-stop* failures: (a) a decode instance process crashes, and (b) a whole machine "
         f"fails, taking down all instances on it. Failures are detected by heartbeats or lost connections. A "
         f"prefill failure is cheaper (the request has not started decoding and can be prefilled again), which "
         f"matches TARRAGON's observation that decode-time failures dominate recovery cost {cite('tarragon')}. "
         f"Byzantine (malicious) behaviour, network partitions and failure of the central controller are outside the "
         f"scope of this work.")

    f31 = peek("fig")
    section("Keeping the prefill-side copy as a backup")
    para(f"Fig. {f31} shows the idea. (1) After prefill, the decode instance pulls the KV cache as usual. (2) Instead "
         f"of freeing the blocks, the prefill instance copies them to its host (CPU) memory and keeps them until the "
         f"request finishes or memory runs short (oldest first). On our lab PC a GPU-to-CPU copy with pinned memory "
         f"runs at about 22 GB/s (Chapter 4), so the 470 MB of a 16,384-token Qwen2.5-1.5B prompt takes about 21 ms, "
         f"off the critical path. (3) If the decode instance fails, (4) a replacement decode instance loads the prompt "
         f"KV from the kept copy and recomputes only the KV of the tokens generated after the hand-off.")
    figure("figures/2026-10-20_design_pd_backup.png",
           "Proposed design: the prefill side keeps its KV copy after the hand-off and serves it back after a decode "
           "failure (steps 1–4).", 15.5)
    e = peek("eq")
    para(f"For a request with an *n*-token prompt and *g* generated tokens, Eq. ({e}) compares recovery time with "
         f"and without the copy:")
    equation("T_{baseline} = T_{rec}(n + g),     T_{ours} = T_{load}(n) + T_{rec}(g | n)")
    para("where T_{rec}(·) is the time to recompute KV on the GPU and T_{load}(n) the time to load the prompt KV from the "
         "copy. Because g is usually much smaller than n for long prompts, most of the recompute is avoided.")

    section("Machine-aware backup placement")
    para(f"If the prefill copy is on the same machine as the decode instance (as under DistServe's Algorithm 2), a "
         f"machine failure loses both. The copy must then be placed, or additionally sent, to a *different* machine. "
         f"Our rule picks the least-loaded holder among the workers on other machines, which is the same idea as "
         f"rack-aware replica placement in HDFS {cite('hdfs')}. The rule itself is simple, but it is important in LLM "
         f"serving because backups compete for limited host memory and the recovery work should be spread evenly "
         f"over the surviving workers. Section 5.3 evaluates the rule in simulation.")

    section("Compressed backups (8-bit)")
    para(f"A backup on another machine must cross the network, and our lab network is only 1 Gbps (Section 5.4). We "
         f"therefore plan to store backups in 8-bit form (INT8 first, and FP8 if it is supported on our GPU), which "
         f"halves the data to be sent. This builds on the idea of compressing the KV cache for network transfer used in "
         f"CacheGen {cite('cachegen')}. Since a lossy backup can change the output of the model after recovery, every "
         f"experiment will compare the outputs with a run without failures. Backups in 4-bit form will be used only "
         f"if they pass this check, because a 2026 preprint reports that Qwen2.5-7B fails with 4-bit KV quantization "
         f"{cite('spectrumkv')}.")

    section("Restoring by loading and recomputing at the same time")
    e2 = peek("eq")
    para(f"The KV of token *i* depends only on tokens 1…*i* (causal attention). Therefore, the GPU can recompute the KV of the "
         f"first *s* tokens while the network delivers the stored KV of tokens *s*+1…*n*, as Cake does for cache reuse "
         f"{cite('cake')}. The restore time for a split point *s* is given by Eq. ({e2}):")
    equation("T_{split}(s) = max( T_{rec}(s),  (n − s) × S_{token} / (c × B) )")
    para("where c is the compression ratio (2 for 8-bit) and B the network bandwidth; the best split s_{opt} minimises "
         "T_{split}. A per-request decision rule then picks the fastest of three options: restore from a copy on the "
         "same machine (if it survived), restore from another machine using s_{opt}, or recompute everything. Because "
         "recomputing occupies the GPU and slows down other requests while a network copy does not, the rule will also "
         "take GPU load into account; its weights will be calibrated from measurements.")

    section("Measuring fault propagation")
    para(f"DistServe's concern is that one decode failure can affect the prefill instances that feed it. A likely "
         f"mechanism in vLLM is that the prefill side keeps the KV of requests destined for a dead decode instance "
         f"until the lease expires, which can fill prefill memory and delay new prompts; a related vLLM bug fix "
         f"describes a prefill KV buffer that accumulated and blocked other prefills {cite('pr12723')}. This is still "
         f"a hypothesis. In the crash experiments we will therefore also record the latency of requests that were "
         f"*not* on the failed instance. If propagation is observed, the held KV cache will be moved to host memory as "
         f"soon as the failure is detected; this frees the prefill GPU, and the moved KV cache then serves as the "
         f"backup.")


def ch4_setup():
    chapter("Experimental Setup")
    t41 = peek("tab")
    section("Hardware")
    para(f"All lab experiments run on one PC allotted to us in the CSE lab (Mon–Fri, 3–5 PM). Its configuration, "
         f"recorded by a read-only probe script on 12 Oct 2026, is listed in Table {t41}.")
    table([
        ["Component", "Value"],
        ["PC", "Dell Precision 3660, Windows 11 Enterprise; Ubuntu 26.04 in WSL2"],
        ["GPU", "1 × NVIDIA RTX A4000, 16 GB, PCIe Gen4 ×16, no NVLink"],
        ["CPU / RAM", "Intel Core i9-12900K (16 cores, 24 threads) / 31.7 GB (15.5 GB visible to WSL)"],
        ["Host↔GPU copy (1 GiB, 5 runs)", "normal memory 12.9 ± 0.3 GB/s; pinned memory 22.3 ± 0.8 GB/s (CPU→GPU)"],
        ["Network", "1 Gbps Ethernet (Intel I219-LM), no RDMA"],
        ["Software", "vLLM 0.31.0, PyTorch 2.13.0, Python 3.12, CUDA 13.2"],
    ], "Lab machine used for all measurements", [5.0, 10.8])

    section("Models and serving settings")
    para(f"We use Qwen2.5-Instruct models {cite('qwen')} with 0.5B, 1.5B and 3B parameters, which fit on a 16 GB GPU. "
         f"The failure experiments use Qwen2.5-1.5B: with 0.5B, recomputing a lost KV cache costs almost nothing, "
         f"which would hide the effect we study, while 1.5B still fits twice on one GPU. Two vLLM workers share the "
         f"GPU (40% of its memory each), and each runs at most 64 requests at a time (vLLM option --max-num-seqs 64). "
         f"Without this cap, in a load test at 32 requests/s each worker accepted about 190 requests at once and its "
         f"output almost stopped, because on WSL the GPU memory spilled into system memory. The cap matters for the "
         f"failure test, since after a crash the surviving worker receives all the load. With the cap, the measured "
         f"capacity is about 20–24 requests/s. We vary the prompt length from 512 to 16,384 tokens to see how the "
         f"costs grow with length; DistServe was evaluated only up to 2,048 tokens {cite('distserve')} (§6.1).")

    section("Workload and metrics")
    para(f"Prompts are the first user turn of ShareGPT conversations {cite('sharegpt')} (cut to 4,000 characters), "
         f"sent with Poisson arrivals at 5, 10 and 16 requests/s (about 25%, 50% and 75% of capacity); each request "
         f"generates 128 tokens. We record time to first token (TTFT), time per output token (TPOT), the extra wait "
         f"(*stall*) of requests interrupted by a crash, and the reload time of a killed worker. Each configuration is "
         f"repeated with different random seeds (5 runs at 10 requests/s, 3 elsewhere), and we report the mean and "
         f"95% confidence interval (t-distribution).")

    section("Failure-injection harness")
    para("A small harness written for this project launches the vLLM workers and records their process IDs, sends "
         "load through a client-side round-robin router, kills a worker at a fixed time (SIGKILL, only to processes it "
         "started itself), restarts it after 5 s, and re-sends each interrupted request to a live worker as its prompt "
         "plus the text generated so far. This is what a system without KV backups must do.")

    section("Placement simulation")
    para("A Monte Carlo simulator models 64 GPUs grouped into machines of k = 2, 4 or 8 GPUs. Each GPU serves 8 "
         "requests and every request has one backup on another GPU, placed by one of four policies: any other GPU "
         "(random), fixed neighbour (a ring, as in DéjàVu), least-loaded (a simplified stand-in for LUMEN's "
         "load-aware placement) and machine-aware least-loaded (ours). We inject either one machine failure or 16 "
         "random GPU failures, and measure the share of interrupted requests whose backup also failed. Each point is "
         "400 trials with seed 42; the simulator is checked against closed-form results (e.g. 15/63 = 23.8% for 16 "
         "random failures out of 64).")


def ch5_results():
    chapter("Initial Results")
    t51, f51 = peek("tab"), peek("fig")
    section("Cost of a crash without KV backups")
    para(f"Table {t51} and Fig. {f51} show what happens when one of the two workers is killed under load. All "
         f"{N_KILL_OK:,} of {N_KILL_REQ:,} requests completed.")

    def ci(m, c, key, nd=2, unit=" s"):
        return f"{float(m[key]):.{nd}f} ± {float(c[key]):.{nd}f}{unit}"

    figure("figures/2026-10-05_kill_w1_r10_timeline.png",
           "One run at 10 requests/s: TTFT (top) and longest gap between two tokens (bottom) per request; orange "
           "points are requests that were on the killed worker and were re-sent.", 10.5)
    table([
        ["Metric (mean ± 95% CI)", "10 requests/s (5 runs)", "16 requests/s (3 runs)"],
        ["Requests interrupted by the kill", ci(K10, K10CI, "n_interrupted", 1, ""), ci(K16, K16CI, "n_interrupted", 1, "")],
        ["Stall of an interrupted request (mean)", ci(K10, K10CI, "stall_mean"), ci(K16, K16CI, "stall_mean")],
        ["Stall of the worst request in a run", ci(K10, K10CI, "stall_max"), ci(K16, K16CI, "stall_max")],
        ["Crash noticed by the router after", ci(K10, K10CI, "detect_s", 3), ci(K16, K16CI, "detect_s", 3)],
        ["Reload time of the killed worker", ci(K10, K10CI, "reload_s", 1), ci(K16, K16CI, "reload_s", 1)],
        ["Mean TTFT: before kill / 30 s after kill / after restart", f"{f2(K10['ttft_before_mean'])} / {f2(K10['ttft_after_mean'])} / "
         f"{f2(K10['ttft_recovered_mean'])} s", f"{f2(K16['ttft_before_mean'])} / {f2(K16['ttft_after_mean'])} / "
         f"{f2(K16['ttft_recovered_mean'])} s"],
    ], "Killing one of two vLLM workers (Qwen2.5-1.5B) on one GPU", [6.3, 4.7, 4.7])
    para("Two observations can be made. First, the cost seen by users is the stall of the interrupted requests, "
         "which have to recompute their whole KV cache on the surviving worker, and the killed worker needs about half "
         "a minute before it can serve again. Second, in our one-GPU setup the surviving worker became *faster* after "
         "the kill, because it no longer shared the GPU. In a real cluster with one GPU per worker, the surviving "
         "worker would instead receive extra load, so this baseline underestimates the cost of a crash. This is "
         "listed as a limitation in Chapter 7.")

    t52, f52 = peek("tab"), peek("fig")
    section("Restoring a KV cache versus recomputing it")
    para(f"To measure the benefit of a backup, we compared, for the same prompt, the TTFT when its KV cache must be "
         f"recomputed (the crash case) with the TTFT when the KV cache is loaded back from CPU memory using vLLM's KV "
         f"offloading, which performs the same CPU-to-GPU block copy that a restore needs. Table {t52} and Fig. {f52} "
         f"show the results (10 prompts per length, 3 runs with a fresh worker, every request checked to have come "
         f"from the expected place).")
    rows = [["Prompt tokens", "0.5B: recompute → restore", "1.5B: recompute → restore", "3B: recompute → restore"]]
    for n in (512, 2048, 8192, 16384):
        cells = [f"{n:,}"]
        for m in ("0.5b", "1.5b", "3b"):
            r = RVR[m][n]
            cells.append(f"{float(r['recompute_ms']):.0f} → {float(r['cpu_restore_ms']):.0f} ms "
                         f"(**{float(r['speedup']):.1f}×** ± {float(r['speedup_ci95']):.1f})")
        rows.append(cells)
    table(rows, "Time to get the KV cache back: recompute vs restore from CPU memory (mean of 3 runs; speedup ± 95% CI)",
          [2.6, 4.4, 4.4, 4.4], font_size=9)
    figure("figures/2026-10-05_rvr2_restore_vs_recompute.png",
           "Left: TTFT for Qwen2.5-1.5B when the KV cache is recomputed, restored from CPU memory, or still on the GPU. "
           "Right: speedup of restore over recompute for three model sizes.", 16.0)
    para(f"Restoring is faster than recomputing at every prompt length. The advantage grows with the prompt length, "
         f"because the recompute time grows quickly with length while the restore time grows slowly (from "
         f"{float(RVR['1.5b'][512]['cpu_restore_ms']):.0f} ms to {float(RVR['1.5b'][16384]['cpu_restore_ms']):.0f} ms "
         f"for Qwen2.5-1.5B). It also grows with the model size, because a larger model needs more computation for "
         f"each byte of KV cache. For Qwen2.5-1.5B at 16,384 tokens, recomputation takes "
         f"{float(RVR['1.5b'][16384]['recompute_ms']):,.0f} ms and restoring takes "
         f"{float(RVR['1.5b'][16384]['cpu_restore_ms']):.0f} ms.")

    f53 = peek("fig")
    section("Backup placement under machine failures (simulation)")
    rows_k = {k: {p: sim_row(k, "machine", 1, p) for p in ("fixed_neighbor", "least_loaded", "machine_aware", "any_other")}
              for k in (2, 4, 8)}
    w16 = [float(sim_row(4, "worker", 16, p)["lost_backup_mean"]) for p in
           ("any_other", "least_loaded", "fixed_neighbor", "machine_aware")]
    para(f"Fig. {f53} shows the share of interrupted requests that also lose their backup when one machine crashes. "
         f"With a fixed neighbour, most backups are on the same machine "
         f"({pct(rows_k[2]['fixed_neighbor']['lost_backup_mean'])}, {pct(rows_k[4]['fixed_neighbor']['lost_backup_mean'])} "
         f"and {pct(rows_k[8]['fixed_neighbor']['lost_backup_mean'])} lost for 2, 4 and 8 GPUs per machine). "
         f"Least-loaded placement loses {pct(rows_k[2]['least_loaded']['lost_backup_mean'])}, "
         f"{pct(rows_k[4]['least_loaded']['lost_backup_mean'])} and {pct(rows_k[8]['least_loaded']['lost_backup_mean'])}, "
         f"and the loss grows with the number of GPUs per machine. Machine-aware placement loses no backups. Under 16 "
         f"random GPU failures, all policies lose about {100 * min(w16):.1f}–{100 * max(w16):.1f}% (16 of 64 GPUs; "
         f"expected 15/63 = 23.8%), because a random second failure can hit any holder.")
    figure("figures/fig2_single_machine_vs_k.png",
           "Simulation: share of interrupted requests whose backup is lost when one machine crashes (64 GPUs, 400 "
           "trials per point; 95% CIs are smaller than the markers).", 11.5)

    f54, t53, e51 = peek("fig"), peek("tab"), peek("eq")
    section("Lab network and the break-even bandwidth")
    para(f"A backup on another machine must be sent over the network before it can be restored. The break-even "
         f"bandwidth B_{{min}}, above which copying the KV cache from another machine is faster than recomputing it, is "
         f"given by "
         f"Eq. ({e51}):")
    equation("B_{min} = S_{KV} / T_{rec}")
    rows = [["Model", "KV of 16,384 tokens", "Recompute (measured)", "Copy at 1 Gbps (calculated)", "Break-even B_{min}"]]
    for m in ("0.5b", "1.5b", "3b"):
        kv_mb = KV_BPT[m] * 16384 / 1e6
        rec_s = float(RVR[m][16384]["recompute_ms"]) / 1000
        rows.append([f"Qwen2.5-{m.upper()}", f"{kv_mb:.1f} MB", f"{rec_s:.2f} s", f"{kv_mb * 8 / 1000:.2f} s",
                     f"{kv_mb * 8 / 1000 / rec_s:.2f} Gbps"])
    para(f"where S_{{KV}} is the KV size and T_{{rec}} the measured recompute time. Table {t53} gives B_{{min}} for our three "
         f"models, and Fig. {f54} plots restore time against link speed for Qwen2.5-1.5B. Copy times are calculated "
         f"at line rate (best case), not measured.")
    figure("figures/2026-10-20_network_breakeven.png",
           "Time to get a 16,384-token Qwen2.5-1.5B KV cache back, against network speed. Network curves are "
           "calculated (bytes / link speed); recompute and same-machine restore are measured.", 11.5)
    table(rows, "Break-even network speed for restoring a 16,384-token KV cache from another machine",
          [2.8, 3.2, 3.2, 3.6, 3.0])
    para("All three break-even speeds are above the 1 Gbps link of the lab, so on our network a full-precision "
         "backup on another machine would take *longer* to restore than recomputing the KV cache. An 8-bit backup "
         "halves the data and brings the 1.5B case just below the recompute time, and loading only part of the cache "
         "while recomputing the rest (Section 3.5) is expected to reduce the time further. Faster links, such as "
         "10 Gbps in the LUMEN testbed and 25 Gbps in the DistServe testbed, are well above the break-even speed. For "
         "this reason, network speed is one of the main parameters in the rest of the study.")

    section("Summary of the initial results")
    numbered([
        f"Restoring a KV cache from a backup is {float(RVR['0.5b'][512]['speedup']):.0f} to "
        f"{float(RVR['3b'][16384]['speedup']):.0f} times faster than recomputing it, and the benefit is largest for "
        f"long prompts and larger models.",
        "Only machine-aware placement keeps backups safe when a whole machine fails.",
        "On a slow network, a backup on another machine needs compression and partial recomputation to be faster "
        "than recomputing. This is the main addition planned for the second half of the semester.",
    ])


def ch6_plan():
    chapter("Timeline and Plan after the Mid-Term")
    t61 = peek("tab")
    para(f"Table {t61} lists the plan until the final report (due 28 Nov 2026). Lab work runs in the allotted slot; code "
         f"is written and tested on a laptop first.")
    table([
        ["Week", "Work", "Done when"],
        ["22–25 Oct", "Run prefill and decode as two vLLM instances on our GPU with a KV connector; measure normal "
                      "latency against the current two-worker setup. Prepare a fundamentals sheet.",
         "A request is prefilled on one instance and decoded on the other"],
        ["26 Oct–1 Nov", "Crash experiment: kill the decode instance; compare vLLM's fail/recompute with restoring "
                         "from the kept prefill-side copy. Also record latency of other requests (fault propagation).",
         "First real result of our design"],
        ["2–8 Nov", "8-bit backups and output-quality check. Second PC (if allotted): send backups to it in the "
                    "background; whole-machine failure test.", "Requests survive a machine failure"],
        ["9–15 Nov", "Load-and-recompute restore and the decision rule; containment if propagation was seen; "
                     "simulator with timing, calibrated from lab numbers (1, 10, 25 Gbps; larger models).",
         "Rule beats \"always recompute\" under load"],
        ["16–22 Nov", "Final runs (≥3 seeds, 95% CIs), figures generated by scripts. Experiments frozen 22 Nov.",
         "All results ready"],
        ["23–28 Nov", "Final report and slides.", "Report submitted"],
    ], "Plan after the mid-term", [2.6, 9.4, 3.8])
    para("**Decision points and fallbacks.** By 28 Oct we will check whether a KV connector works on our WSL setup; "
         "if it does not, we will use the example connector built into vLLM, which stores the KV cache in files and "
         "needs no extra library. By 6 Nov we will check whether a second PC and networking between PCs are available; "
         "if not, whole-machine failures will be studied in the calibrated simulator, while process failures are still "
         "tested on real hardware. The 8-bit backup can be used in all of these cases.",
         indent_first=False)
    para("**Resources requested.** Two to three lab PCs with GPUs in the same time slot (the same RTX A4000 model is "
         "sufficient), permission to open a test port between them, and extra GPU hours where possible. Large GPUs, "
         "NVLink or InfiniBand are not required, because the experiments need separate machines that can fail "
         "independently rather than very powerful ones.", indent_first=False)
    para("**Team.** Devansh Pandey: lab prototype and failure experiments. Anamika Pal: timing simulator, related "
         "work and report writing. Abhinav Bachchas: fundamentals sheet, statistics and figure scripts, slides.",
         indent_first=False)


def ch7_limitations():
    chapter("Limitations")
    para("The current work has the following limitations, which will be addressed or stated clearly in the final "
         "report.", indent_first=False)
    numbered([
        "**One GPU:** Both workers share one GPU, so the crash baseline underestimates the cost of a failure (the "
        "surviving worker speeds up instead of taking extra load), and machine failures cannot yet be tested on real "
        "hardware.",
        "**WSL2 on Windows:** vLLM disables pinned memory on WSL, so our restore times use the slower copy path, and "
        "a native Linux server would restore faster. The default WSL networking also hides servers from other PCs.",
        "**Small models:** We use models with 0.5B to 3B parameters. Larger models need more computation per byte of "
        "KV cache, which favours restoring. Results for larger models will come from the calibrated simulator and "
        "will be labelled as simulated.",
        "**Restore measured with vLLM offloading:** The restore measurement uses the KV offloading feature of vLLM in "
        "place of our backup. It performs the same CPU-to-GPU copy, but it is not yet our own system.",
        "**Calculated network times:** Copy times between machines are calculated from the link speed and not "
        "measured. The real throughput between lab PCs will be measured once a second PC is available.",
        "**Simulation without timing:** The simulator counts lost backups but does not yet model time.",
        "**Work still to be done:** The prefill/decode setup, the compressed backups, the split restore and the "
        "fault propagation measurement are planned but not yet implemented. The prototype is built on vLLM and not "
        "on the original DistServe code.",
    ])


def ch8_conclusion():
    chapter("Conclusion")
    para("This report presented the mid-term progress of our project on fault tolerance for prefill/decode-"
         "disaggregated LLM serving. Disaggregation is widely used for serving LLMs, but its base paper, DistServe, "
         "leaves fault tolerance as future work, and current systems recover from a failed decode instance only by "
         "recomputing. We propose to reuse the copy of the KV cache that the prefill side already has, to keep it on "
         "another machine when needed, and to restore from it quickly even over a slow network.")
    para("The initial measurements on our lab machine show that restoring a KV cache is much faster than recomputing "
         "it. The simulation shows that machine-aware placement keeps backups safe when a machine fails, and the "
         "measurement of the lab network shows why compression and partial recomputation are needed. In the second "
         "half of the semester, this design will be implemented on vLLM and evaluated under real process and machine "
         "failures.")


def references():
    doc.add_heading("References", level=1)
    for i, k in enumerate(ORDER, 1):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.left_indent = Cm(0.9)
        p.paragraph_format.first_line_indent = Cm(-0.9)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(f"[{i}]\t{REFS[k]}")
        set_font(r, 10.5)


def signature(p, name, height_cm=1.1):
    """Inline signature image (from the git-ignored reports/private/) in paragraph p."""
    p.add_run().add_picture(os.path.join(SIG_DIR, SIG_FILE[name]), height=Cm(height_cm))


def signatures():
    doc.add_paragraph()
    t = doc.add_table(rows=1, cols=2)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    left = t.cell(0, 0).paragraphs[0]
    add_runs(left, "**Names of the Students:**")
    for n, _ in STUDENTS:
        add_runs(t.cell(0, 0).add_paragraph(), n)
        p = t.cell(0, 0).add_paragraph()
        add_runs(p, "Signature: ")
        if SIGN["on"]:
            signature(p, n, 1.0)
            add_runs(p, f"   {SIGN['date']}")
        else:
            add_runs(p, "____________")
    right = t.cell(0, 1).paragraphs[0]
    add_runs(right, "**Faculty Advisor:**")
    add_runs(t.cell(0, 1).add_paragraph(), "Dr. Archit Somani")
    add_runs(t.cell(0, 1).add_paragraph(), "Signature: ____________")
    add_runs(t.cell(0, 1).add_paragraph(), "Date: ____________")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sign", action="store_true", help="embed student signatures + date (submission copy)")
    ap.add_argument("--date", default="20-10-2026")
    a = ap.parse_args()
    SIGN["on"], SIGN["date"] = a.sign, a.date
    out = SIGNED_OUT if a.sign else OUT
    os.makedirs(os.path.dirname(out), exist_ok=True)
    setup_styles()
    front_page()
    body = doc.add_section(WD_SECTION.NEW_PAGE)
    add_page_number_footer(body)
    declaration()
    page_break()
    abstract()
    ch1_introduction()
    ch2_related()
    ch3_approach()
    ch4_setup()
    ch5_results()
    ch6_plan()
    ch7_limitations()
    ch8_conclusion()
    references()
    signatures()
    unused = sorted(set(REFS) - set(ORDER))
    if unused:
        print("note: references defined but not cited:", unused)
    doc.save(out)
    print("wrote", out, "|", len(ORDER), "references")


if __name__ == "__main__":
    main()
