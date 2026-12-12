"""Export builders — what ends up inside the downloaded files.

Each test builds a file from plain session dicts (no database) and reads it back with
the same library a user's Word/Excel would use. Authorisation and the SQL that
produces these dicts are covered in tests/integration/test_export_db.py.
"""

import io
import unittest
from datetime import datetime, timezone

from docx import Document
from docx.oxml.ns import qn
from openpyxl import load_workbook

from services.export_data import is_new_format
from services.gradebook_export import build_gradebook
from services.handbook_export import build_handbook, build_transcripts

_RECORD = "I：我是 7B 病房大夜班護理師，交班 7B 12-2 床陳志明先生。\nS：左膝傷口劇烈脹痛 8 分。"


def _session(**overrides: object) -> dict:
    base = {
        "session_id": "11111111-1111-1111-1111-111111111111",
        "student_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "student_name": "王小美",
        "student_email": "mei@example.com",
        "difficulty": "hard",
        "completed_at": datetime(2026, 12, 10, 15, 30, tzinfo=timezone.utc),
        "chat_messages": [
            {"sender": "nurse", "content": "陳先生您好，請問哪裡最不舒服？"},
            {"sender": "patient", "content": "膝蓋脹痛到受不了。"},
            {"sender": "family_0", "content": "是不是傷口裂開了？"},
        ],
        "patient_record": _RECORD,
        "patient_name": "陳志明",
        "patient_age": 68,
        "patient_gender": "男",
        "patient_diagnosis": "左膝全人工關節置換術術後第 1 天",
        "patient_medications": ["Eliquis"],
        "patient_medical_history": ["高血壓", "心房顫動"],
        "patient_allergies": ["Penicillin"],
        "clinical_context": {
            "scenario_title": "術後急性出血與家屬焦慮情境",
            "ward": "7B",
            "bed": "12-2",
            "hospital_day": "術後第 1 天",
            "event": "下床如廁後左膝傷口劇烈脹痛",
            "event_time": "30 分鐘前",
            "vital_signs": {
                "temperature_c": 36.8,
                "heart_rate": 116,
                "respiratory_rate": 22,
                "systolic_bp": 92,
                "diastolic_bp": 58,
                "spo2": 95,
            },
            "key_findings": ["Hemovac 30 分鐘引流 180 mL 鮮血"],
        },
        "family_members": [
            {"name": "陳美玲", "relationship": "妻子", "emotional_state": "非常焦急"},
        ],
        "overall_score": 70,
        "level_label": "良好",
        "isbar_evaluation": {
            **{
                k: {
                    "score": s,
                    "evidence_quotes": [f"{k} 的引述"],
                    "missing_elements": [],
                    "feedback": f"{k} 的評分理由",
                }
                for k, s in zip("ISBAR", (16, 15, 14, 13, 12))
            },
            "hallucination_flags": ["WBC 15,800 未見於對話"],
            "total_score": 70,
        },
        "jse_evaluation": {
            "perspective_taking": {"score": 4, "feedback": "觀點取替的理由"},
            "compassionate_care": {"score": 3, "feedback": "慈悲關懷的理由"},
            "standing_in_shoes": {"score": 2, "feedback": "設身處地的理由"},
            "total_score": 9,
        },
    }
    return {**base, **overrides}


def _legacy(**overrides: object) -> dict:
    return _session(
        isbar_evaluation=None,
        jse_evaluation=None,
        patient_record=None,
        clinical_context=None,
        overall_score=80,
        **overrides,
    )


def _text(data: bytes) -> str:
    """All text in a .docx body, including text inside (nested) table cells."""
    doc = Document(io.BytesIO(data))
    return "\n".join(
        "".join(t.text or "" for t in p.iter(qn("w:t"))) for p in doc.element.body.iter(qn("w:p"))
    )


def _score_tables(data: bytes) -> list:
    """The Part B tables — the only ones whose header row starts with 評分項目."""
    doc = Document(io.BytesIO(data))
    return [t for t in doc.tables if t.rows[0].cells[0].text == "評分項目"]


class HandbookTest(unittest.TestCase):
    def test_is_a_word_document_with_every_part(self) -> None:
        text = _text(build_handbook([_session()]))
        for part in ("致審查專家說明信", "Part A", "Part B", "Part C", "審查專家簽章"):
            self.assertIn(part, text)

    def test_quotes_the_record_and_dialogue_verbatim(self) -> None:
        text = _text(build_handbook([_session()]))
        for line in _RECORD.split("\n"):
            self.assertIn(line, text)
        self.assertIn("護理師：陳先生您好，請問哪裡最不舒服？", text)
        self.assertIn("陳志明：膝蓋脹痛到受不了。", text)
        self.assertIn("陳美玲（妻子）：是不是傷口裂開了？", text)

    def test_shows_the_clinical_baseline(self) -> None:
        text = _text(build_handbook([_session()]))
        self.assertIn("術後急性出血與家屬焦慮情境", text)
        self.assertIn("7B 病房 12-2 床", text)
        self.assertIn("BP 92/58 mmHg", text)
        self.assertIn("Penicillin", text)
        self.assertIn("關卡難度：進階", text)

    def test_students_are_anonymous(self) -> None:
        text = _text(build_handbook([_session()]))
        self.assertIn("受測者 A", text)
        self.assertNotIn("王小美", text)
        self.assertNotIn("mei@example.com", text)

    def test_same_student_keeps_one_label_and_a_second_student_gets_the_next(self) -> None:
        sessions = [
            _session(session_id="s1"),
            _session(session_id="s2"),
            _session(session_id="s3", student_id="bbbbbbbb", student_name="林大同"),
        ]
        text = _text(build_handbook(sessions))
        self.assertEqual(text.count("受測者 A"), 2)
        self.assertEqual(text.count("受測者 B"), 1)
        self.assertIn("3 份模擬測試個案", text)
        self.assertIn("Case #3", text)

    def test_patient_gender_reads_naturally_however_it_was_stored(self) -> None:
        # The scenario model accepts all of these spellings from the LLM.
        for stored, shown in (("男", "68 歲男性，"), ("男性", "68 歲男性，"), ("female", "68 歲女性，"), (None, "68 歲，")):
            text = _text(build_handbook([_session(patient_gender=stored)]))
            self.assertIn(f"陳志明，{shown}7B 病房", text, stored)

    def test_a_low_empathy_score_shows_the_quote_that_cost_the_marks(self) -> None:
        jse = dict(_session()["jse_evaluation"])
        jse["standing_in_shoes"] = {
            "score": 2,
            "feedback": "設身處地的理由",
            "positive_quotes": ["正向一", "正向二", "正向三"],
            "negative_quotes": ["你先不要吵"],
        }
        table = _score_tables(build_handbook([_session(jse_evaluation=jse)]))[0]
        reason = next(r.cells[3].text for r in table.rows if r.cells[0].text.startswith("JSE 設身處地"))
        self.assertIn("正向一", reason)
        self.assertIn("你先不要吵", reason)

    def test_case_order_does_not_follow_the_roster(self) -> None:
        # The export query sorts by student name. If cases kept that order, anyone
        # holding the roster could read 受測者 A, B, C straight back into names.
        sessions = [
            _session(session_id="bbbb", student_id="stu-1", student_name="王小美", patient_record="紀錄甲"),
            _session(session_id="aaaa", student_id="stu-2", student_name="林大同", patient_record="紀錄乙"),
        ]
        text = _text(build_handbook(sessions))
        self.assertLess(text.index("紀錄乙"), text.index("紀錄甲"))
        self.assertLess(text.index("受測者 A"), text.index("紀錄乙"))

    def test_control_characters_in_stored_text_do_not_break_the_document(self) -> None:
        # XML cannot hold these; left in, one pasted character makes a session unexportable.
        dirty = _session(
            patient_record="I：7B 12-2 床\x0b陳志明\x01。",
            chat_messages=[{"sender": "nurse", "content": "您好\x00，我是護理師\x0c。"}],
        )
        text = _text(build_handbook([dirty]))
        self.assertIn("I：7B 12-2 床陳志明。", text)
        self.assertIn("護理師：您好，我是護理師。", text)

    def test_ai_scores_and_reasons_fill_the_part_b_table(self) -> None:
        (table,) = _score_tables(build_handbook([_session()]))
        rows = {r.cells[0].text: r for r in table.rows[1:]}
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows["I：身分確認 (0-20)"].cells[2].text, "16 分")
        self.assertIn("I 的評分理由", rows["I：身分確認 (0-20)"].cells[3].text)
        self.assertIn("I 的引述", rows["I：身分確認 (0-20)"].cells[3].text)
        self.assertEqual(rows["ISBAR 總分 (100)"].cells[2].text, "70 分")
        self.assertEqual(rows["JSE 設身處地 (1-5)"].cells[2].text, "2 分")
        self.assertEqual(rows["JSE 總分 (3-15)"].cells[2].text, "9 分")
        # The expert's own column is always an empty blank to fill in.
        self.assertEqual(rows["I：身分確認 (0-20)"].cells[1].text, "＿＿ 分")

    def test_fabrication_flags_are_listed(self) -> None:
        self.assertIn("WBC 15,800 未見於對話", _text(build_handbook([_session()])))

    def test_hide_ai_blanks_scores_and_reasons_only(self) -> None:
        shown = build_handbook([_session()])
        hidden = build_handbook([_session()], hide_ai=True)

        (table,) = _score_tables(hidden)
        for row in table.rows[1:]:
            self.assertEqual(row.cells[2].text, "", row.cells[0].text)
            self.assertIn(row.cells[3].text, ("", "—"), row.cells[0].text)
            self.assertNotEqual(row.cells[0].text, "")

        text = _text(hidden)
        self.assertNotIn("的評分理由", text)
        self.assertNotIn("WBC 15,800", text)
        # Everything the expert needs to score on their own is unchanged.
        for line in _RECORD.split("\n"):
            self.assertIn(line, text)
        self.assertIn("護理師：陳先生您好，請問哪裡最不舒服？", text)
        self.assertEqual(len(_score_tables(shown)[0].rows), len(table.rows))


class TranscriptsTest(unittest.TestCase):
    def test_names_the_student_and_carries_dialogue_and_record(self) -> None:
        text = _text(build_transcripts([_session()]))
        self.assertIn("王小美", text)
        self.assertIn("護理師：陳先生您好，請問哪裡最不舒服？", text)
        for line in _RECORD.split("\n"):
            self.assertIn(line, text)

    def test_has_no_scores(self) -> None:
        data = build_transcripts([_session()])
        self.assertEqual(_score_tables(data), [])
        self.assertNotIn("的評分理由", _text(data))

    def test_legacy_session_without_record_or_context_still_exports(self) -> None:
        text = _text(build_transcripts([_legacy()]))
        self.assertIn("護理師：陳先生您好，請問哪裡最不舒服？", text)
        self.assertIn("（無紀錄）", text)

    def test_date_is_the_taipei_calendar_day(self) -> None:
        # 18:00 UTC on the 10th is already the 11th in Taipei.
        late = datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)
        self.assertIn("2026-12-11", _text(build_transcripts([_session(completed_at=late)])))

    def test_falls_back_to_email_when_the_student_has_no_name(self) -> None:
        self.assertIn("mei@example.com", _text(build_transcripts([_session(student_name=None)])))


class GradebookTest(unittest.TestCase):
    def _sheet(self, sessions: list[dict]):
        return load_workbook(io.BytesIO(build_gradebook(sessions))).active

    def test_one_row_per_session_under_a_header(self) -> None:
        ws = self._sheet([_session(), _session(session_id="s2")])
        self.assertEqual(ws.max_row, 3)
        header = [c.value for c in ws[1]]
        for column in ("學生姓名", "ISBAR 總分", "同理心總分", "評分制度"):
            self.assertIn(column, header)

    def test_row_carries_every_score(self) -> None:
        ws = self._sheet([_session()])
        row = dict(zip((c.value for c in ws[1]), (c.value for c in ws[2])))
        self.assertEqual(row["學生姓名"], "王小美")
        self.assertEqual(row["電子信箱"], "mei@example.com")
        self.assertEqual(row["難度"], "進階")
        self.assertEqual(row["情境主題"], "術後急性出血與家屬焦慮情境")
        self.assertEqual([row[k] for k in "ISBAR"], [16, 15, 14, 13, 12])
        self.assertEqual(row["ISBAR 總分"], 70)
        self.assertEqual(
            [row["觀點取替"], row["慈悲關懷"], row["設身處地"], row["同理心總分"]], [4, 3, 2, 9]
        )
        self.assertEqual(row["總分"], 70)
        self.assertEqual(row["捏造資訊警示數"], 1)

    def test_completed_time_is_taipei_local(self) -> None:
        ws = self._sheet([_session()])
        row = dict(zip((c.value for c in ws[1]), (c.value for c in ws[2])))
        # 15:30 UTC is 23:30 in Taipei; Excel cells cannot hold a timezone.
        self.assertEqual(row["完成時間"], datetime(2026, 12, 10, 23, 30))

    def test_legacy_row_leaves_the_new_columns_blank(self) -> None:
        ws = self._sheet([_legacy()])
        row = dict(zip((c.value for c in ws[1]), (c.value for c in ws[2])))
        self.assertEqual(row["評分制度"], "舊制")
        self.assertEqual(row["總分"], 80)
        self.assertIsNone(row["ISBAR 總分"])
        self.assertIsNone(row["同理心總分"])
        self.assertIsNone(row["I"])

    def test_control_characters_in_stored_text_do_not_break_the_sheet(self) -> None:
        context = {**_session()["clinical_context"], "scenario_title": "術後\x0b出血\x01情境"}
        ws = self._sheet([_session(clinical_context=context)])
        self.assertEqual(ws.cell(row=2, column=5).value, "術後出血情境")

    def test_text_that_looks_like_a_formula_stays_text(self) -> None:
        # A display name is user-controlled; "=HYPERLINK(...)" must not become a live formula.
        ws = self._sheet([_session(student_name='=HYPERLINK("http://evil","x")')])
        cell = ws.cell(row=2, column=1)
        self.assertEqual(cell.data_type, "s")
        self.assertEqual(cell.value, '=HYPERLINK("http://evil","x")')


class FormatCheckTest(unittest.TestCase):
    def test_new_format_needs_both_tracks(self) -> None:
        self.assertTrue(is_new_format(_session()))
        self.assertFalse(is_new_format(_legacy()))
        self.assertFalse(is_new_format(_session(jse_evaluation=None)))


if __name__ == "__main__":
    unittest.main()
