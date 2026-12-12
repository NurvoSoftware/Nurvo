<script setup lang="ts">
import { computed } from 'vue'
import { DIMENSION_LABELS, ISBAR_SECTIONS, SBAR_RATING_LABEL, SBAR_SECTIONS } from '@/types/game'
import type { DimensionScores, LatestRecord } from '@/types/game'

const props = defineProps<{
  record: LatestRecord
}>()

const DIFFICULTY_LABEL: Record<LatestRecord['difficulty'], string> = {
  easy: '入門',
  medium: '標準',
  hard: '進階',
}

const completedDate = computed(() =>
  new Date(props.record.completed_at).toLocaleDateString('zh-TW', { month: 'long', day: 'numeric' }),
)

// ISBAR-scored sessions: weakest ISBAR section (of 20). Legacy: weakest dimension (of 100).
const weakest = computed(() => {
  const isbar = props.record.isbar_evaluation
  if (isbar) {
    const sec = ISBAR_SECTIONS.reduce((min, cur) => (isbar[cur.key].score < isbar[min.key].score ? cur : min))
    return { label: `${sec.key} ${sec.label}`, score: isbar[sec.key].score, max: 20 }
  }
  const entries = Object.entries(props.record.dimension_scores ?? {}) as [keyof DimensionScores, number][]
  if (!entries.length) return null
  const [key, score] = entries.reduce((min, cur) => (cur[1] < min[1] ? cur : min))
  return { label: DIMENSION_LABELS[key], score, max: 100 }
})

// Identification always gets a line: a wrong bed or name is a patient-safety error,
// so it should be visible even when another section scored lower.
const identification = computed(() => {
  const item = props.record.isbar_evaluation?.I
  if (!item) return null
  const advice = item.missing_elements.length ? `遺漏：${item.missing_elements.join('、')}` : item.feedback
  return { score: item.score, advice }
})

// New-rubric records show the full coaching summary instead; this list is legacy only.
const topImprovements = computed(() =>
  props.record.coaching_summary ? [] : props.record.improvements.slice(0, 3),
)

const sbarGaps = computed(() => {
  const sbar = props.record.sbar_analysis
  if (!sbar) return []
  return SBAR_SECTIONS.filter((s) => sbar[s.key].rating !== 'complete').map((s) => ({
    ...s,
    rating: sbar[s.key].rating,
  }))
})
</script>

<template>
  <router-link
    class="last-record"
    :to="{ name: 'history-detail', params: { sessionId: record.session_id } }"
    :aria-label="`查看上次練習完整報告（${record.overall_score} 分${weakest ? `，最需要加強：${weakest.label}` : ''}）`"
  >
    <header class="last-record-head">
      <div>
        <p class="last-record-eyebrow">上次練習回顧</p>
        <p class="last-record-meta">
          {{ completedDate }} · {{ DIFFICULTY_LABEL[record.difficulty] }}難度 · {{ record.level_label }}
        </p>
      </div>
      <p class="last-record-score">
        <small v-if="record.isbar_evaluation">ISBAR </small>{{ record.overall_score }}<span>/100</span>
        <small v-if="record.jse_evaluation" class="jse-total">同理心 {{ record.jse_evaluation.total_score }}/15</small>
      </p>
    </header>

    <div class="last-record-body">
      <div v-if="weakest" class="last-record-weakest">
        <p class="block-label">最需要加強</p>
        <p class="weakest-name">{{ weakest.label }}</p>
        <p class="weakest-score">{{ weakest.score }} / {{ weakest.max }} 分</p>
      </div>

      <div class="last-record-detail">
        <div v-if="record.coaching_summary" class="last-record-summary">
          <p class="block-label">本次總結</p>
          <p><strong>亮點：</strong>{{ record.coaching_summary.strengths }}</p>
          <p><strong>下次優先改進：</strong>{{ record.coaching_summary.actionable_improvements }}</p>
        </div>
        <p v-if="identification" class="last-record-identification">
          <span class="identification-tag">I 身分確認 {{ identification.score }}/20</span>
          {{ identification.advice }}
        </p>
        <p v-if="topImprovements.length" class="block-label">這次可以注意</p>
        <ul v-if="topImprovements.length" class="last-record-improvements">
          <li v-for="(item, i) in topImprovements" :key="i">{{ item }}</li>
        </ul>
        <div v-if="sbarGaps.length" class="last-record-sbar">
          <span class="block-label">病患紀錄 SBAR 待補：</span>
          <span v-for="gap in sbarGaps" :key="gap.key" class="sbar-chip" :class="gap.rating">
            {{ gap.letter }} {{ gap.label }}（{{ SBAR_RATING_LABEL[gap.rating] }}）
          </span>
        </div>
      </div>
    </div>

    <p class="last-record-more">查看完整報告 →</p>
  </router-link>
</template>

<style scoped>
.last-record {
  display: block;
  text-decoration: none;
  color: inherit;
  cursor: pointer;
  transition: box-shadow 0.2s, transform 0.2s;
  border: 1px solid #fde68a;
  border-left: 4px solid #f59e0b;
  border-radius: 16px;
  background: #fffbeb;
  padding: 18px 20px;
  margin-bottom: 20px;
}

.last-record:hover {
  transform: translateY(-1px);
  box-shadow: 0 10px 24px rgba(245, 158, 11, 0.18);
}

.last-record-more {
  margin: 12px 0 0;
  text-align: right;
  font-size: 13px;
  font-weight: 700;
  color: #b45309;
}

.last-record-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
}

.last-record-eyebrow {
  margin: 0;
  font-size: 16px;
  font-weight: 800;
  color: #92400e;
}

.last-record-meta {
  margin: 4px 0 0;
  font-size: 13px;
  color: #78716c;
}

.last-record-score {
  margin: 0;
  font-size: 32px;
  font-weight: 800;
  color: #b45309;
  line-height: 1;
}

.last-record-identification {
  margin: 0;
  font-size: 13px;
  line-height: 1.6;
  color: #44403c;
}

.identification-tag {
  display: inline-block;
  margin-right: 6px;
  padding: 1px 8px;
  border-radius: 9999px;
  background: #fef3c7;
  color: #92400e;
  font-weight: 700;
}

.last-record-score small {
  font-size: 13px;
  font-weight: 700;
  color: #a8a29e;
}

.last-record-score span {
  font-size: 14px;
  font-weight: 600;
  color: #a8a29e;
}

.last-record-body {
  display: flex;
  gap: 16px;
}

.last-record-weakest {
  flex-shrink: 0;
  min-width: 128px;
  padding: 12px;
  border-radius: 12px;
  background: #ffffff;
  text-align: center;
}

.block-label {
  margin: 0 0 6px;
  font-size: 12px;
  font-weight: 700;
  color: #a16207;
}

.weakest-name {
  margin: 0;
  font-size: 18px;
  font-weight: 800;
  color: #b91c1c;
}

.weakest-score {
  margin: 2px 0 0;
  font-size: 13px;
  color: #78716c;
}

.last-record-detail {
  flex: 1;
  min-width: 0;
}

.last-record-summary {
  margin-bottom: 10px;
  font-size: 14px;
  line-height: 1.7;
  color: #334155;
}

.last-record-summary p:not(.block-label) {
  margin: 0 0 4px;
}

.last-record-score .jse-total {
  display: block;
  margin-top: 4px;
  text-align: right;
}

.last-record-improvements {
  margin: 0 0 10px;
  padding-left: 18px;
  font-size: 14px;
  line-height: 1.7;
  color: #334155;
}

.last-record-sbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.last-record-sbar .block-label {
  margin: 0;
}

.sbar-chip {
  font-size: 12px;
  font-weight: 700;
  padding: 2px 10px;
  border-radius: 999px;
}

.sbar-chip.partial { background: #fef9c3; color: #a16207; }
.sbar-chip.missing { background: #fee2e2; color: #b91c1c; }

@media (max-width: 640px) {
  .last-record-body {
    flex-direction: column;
  }
}
</style>
