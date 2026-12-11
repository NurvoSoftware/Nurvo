"""Word exports: the expert validity handbook, and plain transcripts.

The handbook's layout and every fixed sentence in it are ported from the researcher's
own generator script (「把給期閎的 AI 評分 System Prompt 以及專家審查手冊 1208」), so a
generated handbook matches the one the experts were shown. What changes per export is
Part B: one block per session instead of the three hand-written cases.

What the handbook anonymises is the account: no student name or email, players labelled
受測者 A, B, …, and cases ordered by session id so the labels cannot be matched against a
roster. What it does not touch is what the student wrote or said: the record, the dialogue
and the AI's quotes from them are verbatim, so a student who introduced themselves by their
real name will appear by name. Verbatim text is the study's requirement.
"""

import io
from typing import Any

import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

from services.export_data import (
    DIFFICULTY_LABEL,
    ExportSession,
    clean_text,
    completed_local,
    student_label,
)

_NAVY = (0x1F, 0x4E, 0x79)
_FULL_WIDTH = Inches(6.67)

_ISBAR_ROWS = (
    ("I", "I：身分確認 (0-20)"),
    ("S", "S：現況 (0-20)"),
    ("B", "B：背景 (0-20)"),
    ("A", "A：評估 (0-20)"),
    ("R", "R：建議 (0-20)"),
)
_JSE_ROWS = (
    ("perspective_taking", "JSE 觀點取替 (1-5)"),
    ("compassionate_care", "JSE 慈悲關懷 (1-5)"),
    ("standing_in_shoes", "JSE 設身處地 (1-5)"),
)

_PART_A_ROWS = (
    ("I：身分確認\nIdentification\n(0–20 分)", "檢核交班護理師姓名／單位／班別，以及病患完整姓名、床號、年齡／性別等基本辨識資料之完整度。"),
    ("S：現況\nSituation\n(0–20 分)", "檢核本次發生的核心主訴或急性臨床變化、症狀發生時間點與持續長度之精準度。"),
    ("B：背景\nBackground\n(0–20 分)", "檢核入院診斷、相關慢性病史／手術史、關鍵用藥（如抗凝血劑）及過敏史；若交班出現對話未提及之捏造資訊則予扣分。"),
    ("A：評估\nAssessment\n(0–20 分)", "檢核最新生命徵象（TPR、BP、SpO2）、疼痛／呼吸困難分數與生理評估發現，以及將數據連結主訴之臨床研判。"),
    ("R：建議\nRecommendation\n(0–20 分)", "檢核具體後續處置需求、需醫師確認之醫囑、密切監測指標與追蹤時間點／頻率（排除僅寫「持續觀察」等籠統字眼）。"),
    ("JSE-1：觀點取替\nPerspective Taking\n(1–5 分)", "辨識學習者是否主動確認病患／家屬擔憂、探索症狀對生活脈絡影響、衛教前核對理解程度（排除說教與打斷）。"),
    ("JSE-2：慈悲關懷\nCompassionate Care\n(1–5 分)", "辨識學習者是否展現情緒接納（情緒命名）、表達團隊支持承諾與尊重病患自主隱私（排除冷漠與防衛性反擊）。"),
    ("JSE-3：設身處地\nStanding in Shoes\n(1–5 分)", "辨識學習者是否運用開放式引導、同理轉述（Reflective Listening）與生活化轉譯（排除審問式問診與忽略情緒訊號）。"),
)

_PART_C_ITEMS = (
    ("1. AI 評分寬嚴度整體評估：", "整體而言，您認為目前 AI 的給分標準相較於臨床護理實務要求：\n☐ 過於寬鬆（容易給高分）  ☐ 寬嚴適中（符合臨床標準）  ☐ 過於嚴苛（扣分過重）"),
    ("2. AI 質性回饋與防幻覺機制之臨床教學價值：", "AI 產出的「證據引述」、「捏造資訊警示」與「改進建議」是否具備臨床教學價值，能有效引導新進護理師修正交班與溝通行為？\n☐ 非常同意  ☐ 同意  ☐ 普通  ☐ 不同意  ☐ 非常不同意"),
    ("3. ISBAR 交班指標補充建議（例如：是否有遺漏特定高風險交班關鍵字、或臨床安全紅線項目）：", "\n\n\n"),
    ("4. Jefferson 同理心評分與其他系統改良建議（例如：對病患／家屬情緒安撫的特殊臨床考量）：", "\n\n\n"),
)


# ── Low-level formatting (ported) ─────────────────────────────────────────────


def _east_asia(run: Any, font_name: str = "微軟正黑體", latin_name: str = "Calibri") -> None:
    """Word picks a CJK font from w:eastAsia, which python-docx's font.name never sets."""
    run.font.name = latin_name
    r_pr = run._r.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    r_fonts.set(qn("w:eastAsia"), font_name)


def _run(
    paragraph: Any,
    text: str,
    *,
    size: float,
    bold: bool = False,
    italic: bool = False,
    color: tuple[int, int, int] | None = None,
) -> Any:
    run = paragraph.add_run(clean_text(text))
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor(*color)
    _east_asia(run)
    return run


def _shade(cell: Any, fill_hex: str) -> None:
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>'))


def _margins(cell: Any, top: int = 100, bottom: int = 100, left: int = 140, right: int = 140) -> None:
    tc_mar = OxmlElement("w:tcMar")
    for side, value in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    cell._tc.get_or_add_tcPr().append(tc_mar)


def _borders(table: Any, color: str = "BFBFBF", sz: str = "4") -> None:
    edges = "".join(
        f'<w:{edge} w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        for edge in ("top", "bottom", "left", "right", "insideH", "insideV")
    )
    table._tbl.tblPr.append(parse_xml(f'<w:tblBorders {nsdecls("w")}>{edges}</w:tblBorders>'))


def _row_flag(row: Any, tag: str) -> None:
    """tblHeader repeats the row on each page; cantSplit keeps a row on one page."""
    row._tr.get_or_add_trPr().append(parse_xml(f'<w:{tag} {nsdecls("w")}/>'))


def _paragraph(
    doc: Any,
    text: str = "",
    *,
    bold: bool = False,
    italic: bool = False,
    size: float = 10.5,
    color: tuple[int, int, int] = (0x22, 0x22, 0x22),
    align: Any = WD_ALIGN_PARAGRAPH.LEFT,
    space_before: float = 0,
    space_after: float = 4,
) -> Any:
    p = doc.add_paragraph()
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if text:
        _run(p, text, size=size, bold=bold, italic=italic, color=color)
    return p


def _new_document(header_text: str) -> Any:
    doc = docx.Document()
    for section in doc.sections:  # A4
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = section.bottom_margin = Inches(0.8)
        section.left_margin = section.right_margin = Inches(0.8)

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    style.font.color.rgb = RGBColor(0x22, 0x22, 0x22)
    r_pr = style.element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    r_fonts.set(qn("w:eastAsia"), "微軟正黑體")

    hp = doc.sections[0].header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(hp, header_text, size=8.5, color=(0x77, 0x77, 0x77))
    return doc


def _one_cell_table(doc: Any, fill_hex: str, **margins: int) -> Any:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    cell.width = _FULL_WIDTH
    _shade(cell, fill_hex)
    _margins(cell, **margins)
    return table


def _banner(doc: Any, title: str, subtitle: str) -> None:
    cell = _one_cell_table(doc, "1F4E79", top=160, bottom=160, left=200, right=200).cell(0, 0)
    p1 = cell.paragraphs[0]
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.space_after = Pt(4)
    _run(p1, title, size=15.5, bold=True, color=(0xFF, 0xFF, 0xFF))
    p2 = cell.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.space_after = Pt(0)
    _run(p2, subtitle, size=11, color=(0xD9, 0xE2, 0xF3))


def _section_header(doc: Any, title: str, subtitle: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    p._p.get_or_add_pPr().append(
        parse_xml(
            f'<w:pBdr {nsdecls("w")}>'
            '<w:bottom w:val="single" w:sz="12" w:space="4" w:color="1F4E79"/></w:pBdr>'
        )
    )
    _run(p, title, size=13.5, bold=True, color=_NAVY)
    _paragraph(doc, subtitle, italic=True, size=9.5, color=(0x55, 0x55, 0x55), space_after=6)


def _callout(doc: Any, title: str, lines: list[str | tuple[str, str]]) -> None:
    cell = _one_cell_table(doc, "F2F6FA", top=110, bottom=110, left=160, right=160).cell(0, 0)
    cell._tc.get_or_add_tcPr().append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            '<w:top w:val="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
            '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
            '<w:left w:val="single" w:sz="24" w:space="0" w:color="1F4E79"/>'
            '<w:right w:val="single" w:sz="4" w:space="0" w:color="D0D7DE"/>'
            "</w:tcBorders>"
        )
    )
    p0 = cell.paragraphs[0]
    p0.paragraph_format.space_before = Pt(0)
    p0.paragraph_format.space_after = Pt(4)
    _run(p0, title, size=10.5, bold=True, color=_NAVY)
    for index, line in enumerate(lines):
        p = cell.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2 if index < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.15
        if isinstance(line, tuple):
            _run(p, line[0], size=9.8, bold=True)
            _run(p, line[1], size=9.8)
        else:
            _run(p, line, size=9.8)


# ── Per-session content ───────────────────────────────────────────────────────


def _join(items: list[str]) -> str:
    return "、".join(i for i in items if i) or "無"


def _gender(stored: str | None) -> str:
    """男性 / 女性, or nothing. The scenario model accepts 男, 男性, male, m, … from the LLM."""
    value = (stored or "").strip().lower()
    if value in {"男", "男性", "male", "m"}:
        return "男性"
    if value in {"女", "女性", "female", "f"}:
        return "女性"
    return ""


def _patient_line(session: ExportSession) -> str:
    """「病患：陳志明，68 歲男性，7B 病房 12-2 床｜診斷：…」— as much of it as is known."""
    context = session["clinical_context"] or {}
    who = session["patient_name"] or "（未知）"
    if session["patient_age"] is not None:
        who += f"，{session['patient_age']} 歲{_gender(session['patient_gender'])}"
    if context.get("ward") and context.get("bed"):
        who += f"，{context['ward']} 病房 {context['bed']} 床"
    diagnosis = session["patient_diagnosis"] or "（未知）"
    if context.get("hospital_day"):
        diagnosis += f"（{context['hospital_day']}）"
    return f"病患：{who}｜診斷：{diagnosis}"


def _context_lines(session: ExportSession) -> list[tuple[str, str]]:
    lines = [
        (
            "關鍵病史與用藥：",
            f"病史：{_join(session['patient_medical_history'])}；"
            f"用藥：{_join(session['patient_medications'])}；"
            f"過敏：{_join(session['patient_allergies'])}。",
        )
    ]
    context = session["clinical_context"]
    if context:
        vitals = context.get("vital_signs") or {}
        data = f"{context.get('event_time', '')}{context.get('event', '')}。"
        if vitals:
            data += (
                f"生命徵象：T {vitals.get('temperature_c')}°C、P {vitals.get('heart_rate')} 次/分、"
                f"R {vitals.get('respiratory_rate')} 次/分、"
                f"BP {vitals.get('systolic_bp')}/{vitals.get('diastolic_bp')} mmHg、"
                f"SpO2 {vitals.get('spo2')}%。"
            )
        if context.get("key_findings"):
            data += f"其他發現：{_join(context['key_findings'])}。"
        lines.append(("當前客觀數據：", data))
    if session["family_members"]:
        family = "；".join(
            f"{m['name']}（{m['relationship']}）{m['emotional_state']}" for m in session["family_members"]
        )
        lines.append(("陪伴家屬狀態：", f"{family}。"))
    else:
        lines.append(("陪伴家屬狀態：", "無家屬在旁。"))
    return lines


def _speaker(session: ExportSession, sender: str) -> str:
    if sender == "nurse":
        return "護理師"
    if sender == "patient":
        return session["patient_name"] or "病患"
    if sender.startswith("family_"):
        index = sender.removeprefix("family_")
        members = session["family_members"]
        if index.isdigit() and int(index) < len(members):
            member = members[int(index)]
            return f"{member['name']}（{member['relationship']}）"
        return "家屬"
    return sender


def _case_title(doc: Any, title: str, meta: str) -> None:
    cell = _one_cell_table(doc, "2F5597", top=75, bottom=75, left=140, right=140).cell(0, 0)
    p1 = cell.paragraphs[0]
    p1.paragraph_format.space_after = Pt(2)
    _run(p1, title, size=11, bold=True, color=(0xFF, 0xFF, 0xFF))
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    _run(p2, meta, size=9.2, color=(0xE8, 0xEE, 0xF5))


def _subheading(doc: Any, text: str, space_before: float = 4) -> None:
    _paragraph(doc, text, bold=True, size=9.8, color=_NAVY, space_before=space_before, space_after=2)


def _context_block(doc: Any, session: ExportSession) -> None:
    for prefix, content in _context_lines(session):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.15)
        p.paragraph_format.space_after = Pt(1.5)
        p.paragraph_format.line_spacing = 1.1
        _run(p, "• " + prefix, size=9.0, bold=True)
        _run(p, content, size=9.0)


def _boxed_lines(doc: Any, lines: list[tuple[str, str, tuple[int, int, int]]], fill: str, border: str) -> None:
    """One shaded cell holding `label + text` paragraphs."""
    table = _one_cell_table(doc, fill, top=60, bottom=60, left=105, right=105)
    _borders(table, color=border, sz="4")
    cell = table.cell(0, 0)
    for index, (label, text, label_color) in enumerate(lines):
        p = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
        p.paragraph_format.space_after = Pt(1.2 if index < len(lines) - 1 else 0)
        p.paragraph_format.line_spacing = 1.08
        if label:
            _run(p, label, size=8.8, bold=True, color=label_color)
        _run(p, text, size=8.8)


def _dialogue_block(doc: Any, session: ExportSession) -> None:
    lines = [
        (
            f"{_speaker(session, m.get('sender', ''))}：",
            m.get("content", ""),
            _NAVY if m.get("sender") == "nurse" else (0x44, 0x44, 0x44),
        )
        for m in session["chat_messages"]
    ]
    _boxed_lines(doc, lines or [("", "（無對話紀錄）", _NAVY)], "F9FAFB", "D9D9D9")


def _record_block(doc: Any, session: ExportSession) -> None:
    record = (session["patient_record"] or "").strip()
    # Verbatim, one paragraph per line the student typed. Not splitlines(): that also
    # breaks on form feeds and other characters nobody meant as a new line.
    typed = [line.rstrip("\r") for line in record.split("\n")]
    lines = [("", line, _NAVY) for line in typed] if record else [("", "（無紀錄）", _NAVY)]
    _boxed_lines(doc, lines, "FFFDF7", "E2D4B7")


# (label, field, how many to show). For empathy one quote of each kind: a low score is
# explained by the negative quote, which two positives would otherwise crowd out.
_ISBAR_QUOTES = (("引述", "evidence_quotes", 2),)
_JSE_QUOTES = (("正向", "positive_quotes", 1), ("待改進", "negative_quotes", 1))


def _ai_reason(item: dict[str, Any], quote_kinds: tuple[tuple[str, str, int], ...]) -> str:
    reason = item.get("feedback", "")
    for label, field, limit in quote_kinds:
        quotes = (item.get(field) or [])[:limit]
        if quotes:
            reason += f"\n{label}：" + "".join(f"「{q}」" for q in quotes)
    return reason


def _score_rows(session: ExportSession) -> list[tuple[str, str, str]]:
    """(item, AI score, AI reason) for the ten Part B rows. Totals are recomputed here."""
    isbar = session["isbar_evaluation"] or {}
    jse = session["jse_evaluation"] or {}
    rows = [
        (label, f"{isbar[key]['score']} 分", _ai_reason(isbar[key], _ISBAR_QUOTES))
        for key, label in _ISBAR_ROWS
    ]
    rows.append(("ISBAR 總分 (100)", f"{sum(isbar[k]['score'] for k, _ in _ISBAR_ROWS)} 分", "—"))
    rows += [
        (label, f"{jse[key]['score']} 分", _ai_reason(jse[key], _JSE_QUOTES))
        for key, label in _JSE_ROWS
    ]
    rows.append(("JSE 總分 (3-15)", f"{sum(jse[k]['score'] for k, _ in _JSE_ROWS)} 分", "—"))
    return rows


def _score_table(doc: Any, session: ExportSession, hide_ai: bool) -> None:
    rows = _score_rows(session)
    table = doc.add_table(rows=len(rows) + 1, cols=6)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(table, color="A6A6A6", sz="4")
    widths = [Inches(1.18), Inches(0.66), Inches(0.60), Inches(2.23), Inches(1.15), Inches(0.85)]
    headers = ["評分項目", "專家給分", "AI 給分", "AI 評分理由與證據引述摘要", "專家認同度", "差異備註"]

    _row_flag(table.rows[0], "tblHeader")
    for col, text in enumerate(headers):
        cell = table.rows[0].cells[col]
        cell.width = widths[col]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _shade(cell, "1F4E79")
        _margins(cell, top=48, bottom=48, left=45, right=45)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        _run(p, text, size=8.5, bold=True, color=(0xFF, 0xFF, 0xFF))

    for r, (item, ai_score, ai_reason) in enumerate(rows, start=1):
        row = table.rows[r]
        _row_flag(row, "cantSplit")
        is_total = "總分" in item
        fill = "E8EEF5" if is_total else ("FFFFFF" if r % 2 == 1 else "F8FAFC")
        if hide_ai:
            # Blind review: the expert must not see what the AI decided. The dash on a
            # total row is layout, not a judgement, so it stays.
            ai_score, ai_reason = "", ("—" if is_total else "")
        cells: list[tuple[str, Any, float, bool, tuple[int, int, int] | None]] = [
            (item, WD_ALIGN_PARAGRAPH.LEFT, 8.4, True, None),
            ("＿＿ 分", WD_ALIGN_PARAGRAPH.CENTER, 8.4, is_total, None),
            (ai_score, WD_ALIGN_PARAGRAPH.CENTER, 8.4, is_total, _NAVY),
            (ai_reason, WD_ALIGN_PARAGRAPH.CENTER if is_total else WD_ALIGN_PARAGRAPH.LEFT, 8.1, False, None),
            ("—" if is_total else "☐認同 ☐尚可\n☐落差大", WD_ALIGN_PARAGRAPH.CENTER, 7.9, False, None),
            ("", WD_ALIGN_PARAGRAPH.LEFT, 8.4, False, None),
        ]
        for col, (text, align, size, bold, color) in enumerate(cells):
            cell = row.cells[col]
            cell.width = widths[col]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _shade(cell, fill)
            _margins(cell, top=40, bottom=40, left=45, right=45)
            p = cell.paragraphs[0]
            p.alignment = align
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.06
            if text:
                _run(p, text, size=size, bold=bold, color=color)


def _anonymous_labels(sessions: list[ExportSession]) -> dict[str, str]:
    """student_id → 受測者 A, B, … Z, AA, … in order of first appearance."""
    labels: dict[str, str] = {}
    for session in sessions:
        if session["student_id"] in labels:
            continue
        n, letters = len(labels), ""
        while True:
            n, rem = divmod(n, 26)
            letters = chr(ord("A") + rem) + letters
            if n == 0:
                break
            n -= 1
        labels[session["student_id"]] = f"受測者 {letters}"
    return labels


def _to_bytes(doc: Any) -> bytes:
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


# ── Public builders ───────────────────────────────────────────────────────────


def _cover(doc: Any, count: int) -> None:
    _banner(
        doc,
        "AI 臨床溝通與交班評分系統（Nurvo 護理溝通系統）",
        "專家效度審查手冊（ISBAR 交班指標與 JSE-HP 同理心評分驗證版）",
    )
    _paragraph(doc, space_after=3)
    _callout(
        doc,
        "【致審查專家說明信】",
        [
            "敬愛的臨床專家您好：感謝您百忙之中撥冗參與本研究之專家效度審查。",
            ("研究系統簡介：", "「Nurvo（護理溝通系統）」為一套結合生成式 AI 之護病溝通模擬訓練系統，旨在協助新進護理師與護生練習臨床同理溝通與結構化交班。"),
            ("雙軌評分架構：", "系統後端依據「ISBAR 交班架構（滿分 100 分，五構面各 20 分）」評估病歷交班完整度，並依據「Jefferson 同理心量表醫療人員版核心構面（JSE-HP，滿分 15 分，三構面各 1–5 分）」分析護病對話之同理心表現。"),
            ("審查步驟說明：", f"請您先填寫下方基本資料並完成「Part A：AI 評分規準適切性審查」；接著請翻閱第貳部分所附之「{count} 份模擬測試個案」，針對個案中的護病對話與 ISBAR 交班紀錄進行獨立盲測給分，並填寫「Part B：專家與 AI 評分一致性檢核表」及「Part C：整體質性回饋」。"),
        ],
    )
    _paragraph(doc, space_after=3)


def _expert_details(doc: Any) -> None:
    info = doc.add_table(rows=2, cols=4)
    info.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(info)
    info_widths = [Inches(1.2), Inches(2.13), Inches(1.2), Inches(2.14)]
    info_text = [["專家姓名：", "", "服務機構／單位：", ""], ["現任職稱：", "", "臨床／教學年資：", "      年"]]
    for r, row in enumerate(info.rows):
        for c, cell in enumerate(row.cells):
            is_label = c % 2 == 0
            cell.width = info_widths[c]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _margins(cell, top=75, bottom=75, left=100, right=100)
            if is_label:
                _shade(cell, "EDF2F8")
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
            if info_text[r][c]:
                _run(cell.paragraphs[0], info_text[r][c], size=10, bold=is_label)


def _part_a(doc: Any) -> None:
    """The rubric, for the expert to rate each criterion 1–4 (content validity)."""
    _section_header(
        doc,
        "第壹部分：AI 評分規準與理論對應檢核表（Part A – CVI 內容效度審查）",
        "請依據您對臨床交班與護病溝通之專業判斷，評估本系統將理論轉化為 AI 評分指標的適切程度（1＝非常不適切，2＝不適切，3＝適切，4＝非常適切）。",
    )
    part_a = doc.add_table(rows=len(_PART_A_ROWS) + 1, cols=7)
    part_a.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(part_a, color="A6A6A6", sz="4")
    a_widths = [Inches(1.18), Inches(2.79), Inches(0.32), Inches(0.32), Inches(0.32), Inches(0.32), Inches(1.42)]
    _row_flag(part_a.rows[0], "tblHeader")
    for c, text in enumerate(["評估構面\n(配分)", "AI 評分指標與給分規準摘要", "1", "2", "3", "4", "具體修正建議"]):
        cell = part_a.rows[0].cells[c]
        cell.width = a_widths[c]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _shade(cell, "1F4E79")
        _margins(cell, top=75, bottom=75, left=65, right=65)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(0)
        _run(p, text, size=9.2, bold=True, color=(0xFF, 0xFF, 0xFF))
    for r, (dimension, summary) in enumerate(_PART_A_ROWS, start=1):
        row = part_a.rows[r]
        _row_flag(row, "cantSplit")
        for c in range(7):
            cell = row.cells[c]
            cell.width = a_widths[c]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _shade(cell, "FFFFFF" if r % 2 == 1 else "F7F9FC")
            _margins(cell, top=65, bottom=65, left=65, right=65)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.12
            if c == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _run(p, dimension, size=9.0, bold=True, color=_NAVY)
            elif c == 1:
                _run(p, summary, size=9.0)
            elif c <= 5:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _run(p, "☐", size=11)


def _part_b(doc: Any, sessions: list[ExportSession], hide_ai: bool) -> None:
    """One block per session: the facts, the dialogue, the record, and the score table."""
    count = len(sessions)
    case_range = "Case #1" if count == 1 else f"Case #1 至 Case #{count}"
    _section_header(
        doc,
        "第貳部分：模擬測試個案與專家盲測評分表（Part B – 評分一致性驗證）",
        f"以下提供 {count} 份不同難度與表現水準之模擬測試個案（{case_range}）。請您依據臨床專業標準先進行獨立給分，並檢視 AI 系統之評分與回饋是否具備臨床一致性。",
    )
    labels = _anonymous_labels(sessions)
    for index, session in enumerate(sessions, start=1):
        if index > 1:
            doc.add_page_break()
        context = session["clinical_context"] or {}
        difficulty = DIFFICULTY_LABEL.get(session["difficulty"], session["difficulty"])
        title = f"【測試個案 Case #{index}】{labels[session['student_id']]}｜關卡難度：{difficulty}"
        if context.get("scenario_title"):
            title += f"｜{context['scenario_title']}"
        _case_title(doc, title, _patient_line(session))

        _subheading(doc, "1. 情境設定與客觀臨床資料")
        _context_block(doc, session)
        _subheading(doc, "2. 護病完整對話紀錄（供評估 JSE 同理心表現）", space_before=3)
        _dialogue_block(doc, session)
        _subheading(doc, "3. 學習者提交之 ISBAR 交班紀錄（供評估交班完整度）")
        _record_block(doc, session)
        _subheading(doc, f"4. Case #{index} 專家盲測與 AI 評分一致性檢核表（Part B）")
        _score_table(doc, session, hide_ai)

        flags = (session["isbar_evaluation"] or {}).get("hallucination_flags") or []
        if flags and not hide_ai:
            p = _paragraph(doc, size=8.8, space_before=3, space_after=0)
            _run(p, "AI 捏造資訊警示：", size=8.8, bold=True, color=(0xB9, 0x1C, 0x1C))
            _run(p, "；".join(flags), size=8.8)


def _part_c(doc: Any, count: int) -> None:
    _section_header(
        doc,
        "第參部分：整體質性回饋與系統改良建議（Part C）",
        f"在完成上述評分規準審查與 {count} 份模擬個案比對後，敬請提供您對本 AI 評分系統的整體臨床指導建議。",
    )
    part_c = doc.add_table(rows=len(_PART_C_ITEMS), cols=1)
    part_c.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(part_c, color="A6A6A6", sz="4")
    for index, (question, body) in enumerate(_PART_C_ITEMS):
        cell = part_c.cell(index, 0)
        cell.width = _FULL_WIDTH
        _shade(cell, "FFFFFF" if index % 2 == 0 else "F8FAFC")
        _margins(cell, top=110, bottom=110, left=140, right=140)
        p1 = cell.paragraphs[0]
        p1.paragraph_format.space_after = Pt(6)
        _run(p1, question, size=10.5, bold=True, color=_NAVY)
        p2 = cell.add_paragraph()
        p2.paragraph_format.space_after = Pt(0)
        p2.paragraph_format.line_spacing = 1.3
        _run(p2, body, size=10)


def _closing(doc: Any) -> None:
    _paragraph(doc, space_after=8)
    signature = doc.add_table(rows=1, cols=2)
    signature.alignment = WD_TABLE_ALIGNMENT.CENTER
    _borders(signature)
    # The script hard-coded the year; a generated handbook leaves it for the expert.
    for c, (text, width) in enumerate(
        (
            ("審查專家簽章：＿＿＿＿＿＿＿＿＿＿＿＿＿＿＿", Inches(3.8)),
            ("審查日期：＿＿＿＿ 年 ＿＿＿ 月 ＿＿＿ 日", Inches(2.87)),
        )
    ):
        cell = signature.cell(0, c)
        cell.width = width
        _shade(cell, "EDF2F8")
        _margins(cell, top=120, bottom=120, left=140, right=140)
        cell.paragraphs[0].paragraph_format.space_after = Pt(0)
        _run(cell.paragraphs[0], text, size=10, bold=True)

    _paragraph(
        doc,
        "再次衷心感謝您的專業指導與協助！本審查資料僅供學術研究與系統品質精進之用。",
        italic=True,
        size=9.5,
        color=(0x55, 0x55, 0x55),
        align=WD_ALIGN_PARAGRAPH.CENTER,
        space_before=12,
    )


def build_handbook(sessions: list[ExportSession], *, hide_ai: bool = False) -> bytes:
    """The expert validity handbook. Every session must be ISBAR/JSE-scored."""
    # The caller's order is by student name; a session id says nothing about who played.
    sessions = sorted(sessions, key=lambda s: str(s["session_id"]))
    doc = _new_document("AI 臨床溝通與交班評分系統（Nurvo 護理溝通系統）｜專家效度審查手冊（ISBAR 版）")

    _cover(doc, len(sessions))
    _expert_details(doc)
    _part_a(doc)
    doc.add_page_break()
    _part_b(doc, sessions, hide_ai)
    doc.add_page_break()
    _part_c(doc, len(sessions))
    _closing(doc)
    return _to_bytes(doc)


def build_transcripts(sessions: list[ExportSession]) -> bytes:
    """Dialogue and the nurse's record for each session — named, and without scores."""
    doc = _new_document("Nurvo 護理溝通系統｜對話逐字稿與護理紀錄")
    _banner(doc, "對話逐字稿與護理紀錄", f"共 {len(sessions)} 場練習")
    _paragraph(doc, space_after=3)

    for index, session in enumerate(sessions, start=1):
        if index > 1:
            doc.add_page_break()
        context = session["clinical_context"] or {}
        difficulty = DIFFICULTY_LABEL.get(session["difficulty"], session["difficulty"])
        title = f"【第 {index} 場】{student_label(session)}｜{completed_local(session):%Y-%m-%d}｜難度：{difficulty}"
        if context.get("scenario_title"):
            title += f"｜{context['scenario_title']}"
        _case_title(doc, title, _patient_line(session))

        _subheading(doc, "1. 情境設定")
        _context_block(doc, session)
        _subheading(doc, "2. 對話逐字稿", space_before=3)
        _dialogue_block(doc, session)
        _subheading(doc, "3. 護理紀錄")
        _record_block(doc, session)

    return _to_bytes(doc)
