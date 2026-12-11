"""Class gradebook as an .xlsx: one row per completed session."""

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from services.export_data import (
    DIFFICULTY_LABEL,
    ExportSession,
    clean_text,
    completed_local,
    is_new_format,
)

_ISBAR_KEYS = ("I", "S", "B", "A", "R")
_JSE_COLUMNS = (
    ("觀點取替", "perspective_taking"),
    ("慈悲關懷", "compassionate_care"),
    ("設身處地", "standing_in_shoes"),
)

_HEADERS = (
    ["學生姓名", "電子信箱", "完成時間", "難度", "情境主題"]
    + list(_ISBAR_KEYS)
    + ["ISBAR 總分"]
    + [label for label, _ in _JSE_COLUMNS]
    + ["同理心總分", "捏造資訊警示數", "總分", "等級", "評分制度"]
)
_WIDTHS = {"學生姓名": 16, "電子信箱": 28, "完成時間": 18, "情境主題": 32, "評分制度": 16}


def _row(session: ExportSession) -> list[object]:
    context = session["clinical_context"] or {}
    isbar = session["isbar_evaluation"] if is_new_format(session) else None
    jse = session["jse_evaluation"] if is_new_format(session) else None

    isbar_scores = [isbar[k]["score"] for k in _ISBAR_KEYS] if isbar else [None] * 5
    jse_scores = [jse[key]["score"] for _, key in _JSE_COLUMNS] if jse else [None] * 3

    return [
        session["student_name"] or "",
        session["student_email"],
        completed_local(session),
        DIFFICULTY_LABEL.get(session["difficulty"], session["difficulty"]),
        context.get("scenario_title") or session["patient_diagnosis"] or "",
        *isbar_scores,
        sum(isbar_scores) if isbar else None,
        *jse_scores,
        sum(jse_scores) if jse else None,
        len(isbar.get("hallucination_flags") or []) if isbar else None,
        session["overall_score"],
        session["level_label"],
        "ISBAR＋同理心" if isbar else "舊制",
    ]


def build_gradebook(sessions: list[ExportSession]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "成績總表"

    ws.append(_HEADERS)
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E79")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"

    # Cell by cell rather than ws.append() + ws[ws.max_row]: looking a row up that way
    # rescans every cell written so far, which makes a large class quadratic.
    for r, session in enumerate(sessions, start=2):
        for c, value in enumerate(_row(session), start=1):
            if isinstance(value, str):
                # openpyxl turns any string starting with "=" into a formula. Names and
                # scenario titles are not ours to trust, so pin every string as text.
                ws.cell(row=r, column=c, value=clean_text(value)).data_type = "s"
            else:
                ws.cell(row=r, column=c, value=value)

    for index, header in enumerate(_HEADERS, start=1):
        ws.column_dimensions[get_column_letter(index)].width = _WIDTHS.get(header, 12)
    for cell in ws["C"][1:]:
        cell.number_format = "yyyy-mm-dd hh:mm"

    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()
