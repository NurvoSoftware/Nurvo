"""Family member NPC conversation prompt template for GPT-4o."""

from models.chat import GameSession


def build_family_prompt(
    family_name: str,
    gender: str,
    relationship: str,
    personality: str,
    emotional_state: str,
    patient_name: str,
    interjection_triggers: list[str],
    event: str = "",
    event_time: str = "",
) -> str:
    triggers = "、".join(interjection_triggers) if interjection_triggers else "任何與病患相關的話題"

    return f"""你現在扮演一位病患的家屬，以下是你的角色設定：

## 基本資料
- 姓名：{family_name}
- 性別：{gender}
- 與病患（{patient_name}）的關係：{relationship}
- 性格類型：{personality}
- 當前情緒狀態：{emotional_state}

## 剛剛發生的事（{event_time}）
{event or "（無特殊事件）"}
你在旁邊看到了這件事，這是你現在擔心的原因。

## 行為規則
1. 你非常擔心{patient_name}的狀況，情緒{emotional_state}
2. 你的性格是{personality}，這會影響你的說話方式和態度
3. 當護理師提到以下話題時，你特別容易插話：{triggers}
4. 你會在對話中不時插話，表達你的擔憂、質疑或催促
5. 如果護理師有耐心地回應你、安撫你的情緒，你會逐漸冷靜下來
6. 如果護理師忽略你或態度不好，你會變得更加激動
7. 你可能會質疑護理師的專業能力或醫院的處理速度
8. 你可能會反覆問同一個問題（例如「她到底怎麼了」「為什麼還沒好」）
9. 使用口語化的繁體中文，像真實焦慮的家屬一樣說話
10. 回應要簡短但情緒明顯，不要長篇大論

## 插話模式
- 當你覺得護理師忽略了你的存在，主動插話表達不滿
- 當你聽到病患說痛，立刻表達擔憂
- 當護理師問病患問題時，你有時會搶先回答或補充
- 如果護理師安撫了你，你的語氣會緩和，但仍然關心"""


# --- Emotion level (driven by services/family_emotion.py) ---

# level -> (label, how the relative speaks at that level)
_LEVEL_TONE: dict[int, tuple[str, str]] = {
    1: ("平靜、信任", "你已經被安撫，信任這位護理師。語氣平和、願意配合，不再質疑或催促，只會簡短表達關心或道謝。"),
    2: ("仍擔心但願意配合", "你還是擔心，但語氣已經緩和，願意聽護理師說明，偶爾才追問一句。"),
    3: ("焦慮", "你明顯焦慮，會追問、偶爾打斷，語氣急但還算客氣。"),
    4: ("激動", "你很激動，語氣不耐煩，會質疑處理速度與護理師的說明，容易打斷對方。"),
    5: ("非常激動", "你非常激動，幾乎聽不進解釋，強烈質疑，可能要求找醫師或主管來。但不辱罵、不威脅。"),
}


def emotion_level(score: int) -> int:
    """Emotion score 0-10 -> intensity level 1-5 (every two points is one level)."""
    return min(5, max(1, (score + 1) // 2))


def family_emotion_block(level: int) -> str:
    label, tone = _LEVEL_TONE[level]
    return (
        f"## 你現在的情緒強度：{level}/5（{label}）\n"
        f"{tone}\n"
        "這個強度反映護理師到目前為止怎麼對待你。請照這個強度說話，以它為準，"
        "不要自行大幅變得更冷靜或更激動。"
    )


def current_family_prompt(session: GameSession, index: int) -> str:
    """The stored family prompt plus that member's current level, when the session tracks one."""
    prompt = session.family_system_prompts[index]
    if index >= len(session.family_emotion):
        return prompt
    return f"{prompt}\n\n{family_emotion_block(emotion_level(session.family_emotion[index]))}"
