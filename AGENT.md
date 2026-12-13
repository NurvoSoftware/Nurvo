# AI Agent Guidelines (AGENT.md)

This document provides instructions and context for AI agents (like GitHub Copilot, Cursor, etc.) working on the **Nurvo** project.

## 1. Context & Role
You are acting as an expert Full Stack Developer specializing in **Vue 3**, **TypeScript**, **Python (FastAPI)**, and **AI Integrations**. Your goal is to maintain high code quality, ensure type safety, and follow modern best practices for this **nurse-patient communication simulation game**.

**Important**: When executing tasks, always refer to `SPEC.md` for specific requirements, feature details, and architectural guidelines. Ensure your implementation aligns with the project specifications outlined there.

## 2. Project Structure & Scope
- **Root Directory**: Contains backend configuration, Python environment (`venv`), and general project docs.
- **`nurvofronted/`**: Contains the complete frontend application (Vue 3 + Vite).
- **`nurvobackend/`**: Contains the backend application (FastAPI).

**When working on files:**
- Always check which directory you are in.
- If editing frontend code, ensure you are working within `nurvofronted/`.
- If editing backend code, ensure you are working within `nurvobackend/`.

## 3. Technology Standards

### Frontend (Vue 3 + TS)
- **Composition API**: Always use `<script setup lang="ts">`.
- **Framework & Tooling**: Vue 3, Vite, Vue Router, Vitest.
- **Typing**: Use strict TypeScript types. Avoid `any` whenever possible.
- **State**: Use Pinia for global state management.
- **Styling**: Scoped CSS is preferred unless utilizing a global utility framework.
- **Components**: Follow the Single File Component (SFC) pattern.
- **File Naming**: PascalCase for components (e.g., `userProfile.vue` -> `UserProfile.vue`).

### Backend (Python + FastAPI)
- **Framework**: FastAPI (Python 3.x).
- **Type Hinting**: Use Python type hints heavily (Pydantic models are preferred).
- **Async**: Utilize `async/await` for I/O bound operations (DB calls, API requests).
- **Style**: Follow PEP 8 guidelines.
- **Dependencies**: Always ask to update `requirements.txt` if a new package is introduced.

## 4. External Integrations
- **PostgreSQL**: Authentication + data persistence. Backend uses an `asyncpg` pool (`db.py`); auth is custom JWT — Google OAuth + email/password in `routers/auth.py`, **no Supabase**. Completed sessions are persisted best-effort by `persist.py`. Manage `DATABASE_URL` / `JWT_SECRET_KEY` via environment variables.
- **AI Services**:
    - **Eleven Labs**: For Text-to-Speech (TTS) voice synthesis.
    - **OpenAI GPT-4o (via OpenAI API)**: For LLM-based scenario generation, NPC conversation, and scoring analysis.
- **Handling AI APIs**: These are paid/limited APIs. Ensure robust error handling (e.g., graceful handling of rate limits or API failures).

## 5. Task Management
- If a task involves multiple steps (e.g., "Create a simulation scenario"), break it down:
    1.  Create frontend UI components for the scenario.
    2.  Implement backend logic to fetch AI-generated scripts (OpenAI GPT-4o).
    3.  Integrate TTS (Eleven Labs) for voice output.
    4.  Ensure data persistence via Postgres (`persist.py`, for completed sessions).

## 6. Common Commands
- **Frontend Dev**: `cd nurvofronted && npm run dev`
- **Backend Setup**: `source venv/bin/activate` (then run server from `nurvobackend/`)

## 7. Safety & Security
- **NEVER** output real API keys or secrets in code blocks.
- **ALWAYS** suggest using `.env` files for sensitive data.
- **ALWAYS** check `.gitignore` before creating new large files or directories that shouldn't be committed.

## 8. WebSocket Chat Protocol
- Browser endpoint: `ws://host/api/chat/{session_id}` (`session_id` is carried in the path; the session loop starts on connect, no handshake frame).
- **Client → Server**：
    - `{ type: "nurse_message", targets: ["patient"|"family_0"|"family_1"|"family_2", ...], content: "..." }`：一句話可同時對多人說（群組聊天）。後端只記一筆；名單依「病患→家屬1→家屬2→家屬3」順序逐一判斷家屬情緒並回話，後面的人看得到前面的回話；某人回話失敗只對那人送 `error`，其他人照常。只有單獨對病患說時才檢查家屬插話。舊格式 `target: "..."`（單一對象）仍接受。
    - `{ type: "activity", kind: "typing_start"|"typing_end"|"audio_start"|"audio_end"|"connection_resumed" }`：通知後端使用者活動狀態，暫停或恢復閒置偵測。
- **Server → Client**：
    - `{ type: "npc_message", sender, content, message_id, elapsed_seconds, is_interjection?, is_proactive? }`
    - `{ type: "npc_audio", message_id, audio_base64 }`：音訊後補，前端用 `message_id` 掛回既有訊息。
    - `{ type: "typing", sender }`、`{ type: "timer_update"|"timer_expired", ... }`、`{ type: "error", message, retryable }`
- 後端會在使用者閒置超過 `PROACTIVE_IDLE_THRESHOLDS[streak]` 秒時主動推送 NPC 訊息（`is_proactive: true`）；使用者送出 `nurse_message` 會將 streak 重置為 0（影響下次門檻與強度），無總次數上限。
