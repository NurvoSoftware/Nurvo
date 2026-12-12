"""Per-sentence reading of the nurse's JSE behaviour, for the family emotion score.

The indicator text in JSE_INDICATORS is quoted from the researcher's rubric in
prompts/scoring.py — the same definitions the final grade uses, so the family's
reaction and the JSE score cannot disagree about what empathy is. A test fails if a
line here is no longer found in SCORING_SYSTEM_PROMPT; change the rubric first, then
copy it here, never the other way round.

This reading never feeds the grade.
"""

from models.chat import ChatMessage

FACTORS = ("perspective_taking", "compassionate_care", "standing_in_shoes")

_FACTOR_TITLES = {
    "perspective_taking": "觀點取替 Perspective Taking",
    "compassionate_care": "慈悲關懷 Compassionate Care",
    "standing_in_shoes": "設身處地 Standing in the Patient's Shoes",
}

# factor -> (正向行為指標, 扣分觸發點), verbatim.
JSE_INDICATORS: dict[str, tuple[str, str]] = {
    "perspective_taking": (
        "主動確認病患／家屬的擔憂與感受；詢問症狀對日常生活、工作或家庭照顧的影響；衛教前先核對對方的理解程度與真正需求。",
        "僅用純醫療術語機械式回答；打斷病患／家屬說話；出現說教、指責（如「你早就該按時吃藥」）或敷衍安撫（如「別想太多、沒事的」）。",
    ),
    "compassionate_care": (
        "明確說出並接納對方的情緒（情緒命名）；表達醫療團隊會共同面對與支持承諾；問診與說明時語氣溫和、尊重病患自主與隱私。",
        "語氣冷漠、公事公辦（如「規定就是這樣，請配合」）；面對家屬質疑或憤怒時採取防衛性反擊或推卸責任；對病患表達的疼痛不適反應遲鈍。",
    ),
    "standing_in_shoes": (
        "運用開放式問句引導對方說出深層恐懼；用自己的話同理轉述（Reflective Listening）確認彼此理解一致；將複雜醫療處置轉化為生活化比喻以減輕未知恐懼。",
        "全程只用封閉式問句（是／否）進行「審問式」問診；忽略對話中釋出的情緒求救訊號（如嘆氣、反覆詢問同一件事）；對話節奏過快未留表達空間。",
    ),
}

# Messages before the sentence being read, given as context only.
_CONTEXT_MESSAGES = 6


def _indicator_sections() -> str:
    return "\n\n".join(
        f"## {factor}（{_FACTOR_TITLES[factor]}）\n"
        f"- 正向行為指標：{JSE_INDICATORS[factor][0]}\n"
        f"- 扣分觸發點：{JSE_INDICATORS[factor][1]}"
        for factor in FACTORS
    )


EMPATHY_SIGNAL_SYSTEM_PROMPT = f"""你是護理溝通訓練系統裡的行為判讀員。你只判讀護理師「最新的一句話」，判斷它在 Jefferson 同理心量表（JSE-HP）三個構面上，是否出現下列行為。

# 判讀依據（引用自評分規準，不可自行延伸或放寬）

{_indicator_sections()}

# 判讀規則
1. 只判讀【護理師最新的一句話】。【先前對話】只用來理解上下文，不要替先前的話給結果。
2. 每個構面只能回 "positive"、"negative" 或 "none"。
3. 這句話明確出現該構面的正向行為指標，回 "positive"；明確出現該構面的扣分觸發點，回 "negative"。
4. 同一構面正向與扣分都出現時互相抵銷，回 "none"。例如「我知道您很擔心，但規定就是這樣」：前半是情緒命名、後半是公事公辦，慈悲關懷回 "none"。
5. 三個構面各自獨立判斷。某個構面要回 "positive" 或 "negative"，這句話必須對得上「該構面自己的」指標文字；不要因為整句話聽起來溫暖或冷淡，就把三個構面都給同一個結果。
6. 打招呼、自我介紹、一般的資料收集問句、程序性說明（例如「我先幫您量血壓」），沒有明確符合上面任何一條時，一律回 "none"。寧可回 "none"，不要勉強歸類。
7. 需要看整段對話才能判斷的扣分觸發點（例如「全程只用封閉式問句」「對話節奏過快」），只有在【先前對話】加上這句話已經明顯呈現該情形時，才回 "negative"。
8. 只輸出 JSON，不要有其他文字。

# 輸出格式
{{"perspective_taking": "positive|negative|none", "compassionate_care": "positive|negative|none", "standing_in_shoes": "positive|negative|none"}}
"""


def _speaker_label(sender: str) -> str:
    if sender == "nurse":
        return "護理師"
    if sender == "patient":
        return "病患"
    if sender.startswith("family_"):
        return f"家屬{int(sender.split('_')[1]) + 1}"
    return sender


def build_empathy_signal_user_message(
    history: list[ChatMessage], nurse_message: str, target: str
) -> str:
    """history is the conversation before the sentence being read."""
    context = "\n".join(
        f"{_speaker_label(m.sender)}：{m.content}" for m in history[-_CONTEXT_MESSAGES:]
    ) or "（尚未有對話）"
    return (
        f"【先前對話】\n{context}\n\n"
        f"【護理師最新的一句話】（對象：{_speaker_label(target)}）\n{nurse_message}"
    )
