<script setup lang="ts">
import { computed } from 'vue'

import RadarChart from '@/components/dashboard/RadarChart.vue'
import { ISBAR_SECTIONS, JSE_FACETS } from '@/types/game'
import type { CoachingSummary, IsbarEvaluation, JseEvaluation, ScoreResult } from '@/types/game'

// The report body for sessions scored on the dual-track rubric. The two tracks stay
// visually separate on purpose: the researcher asked that ISBAR (the record) and
// empathy (the dialogue) never be blended into one number.
const props = defineProps<{
  score: ScoreResult
}>()

const isbar = computed(() => props.score.isbar_evaluation as IsbarEvaluation)
const jse = computed(() => props.score.jse_evaluation as JseEvaluation)
const coaching = computed(() => props.score.coaching_summary as CoachingSummary | null)

const isbarAxes = computed(() =>
  ISBAR_SECTIONS.map((sec) => ({
    label: `${sec.key} ${sec.label}`,
    value: isbar.value[sec.key].score,
    max: 20,
  })),
)

const jseAxes = computed(() =>
  JSE_FACETS.map((f) => ({ label: f.label, value: jse.value[f.key].score, max: 5 })),
)

function band(ratio: number): string {
  if (ratio >= 0.85) return 'excellent'
  if (ratio >= 0.7) return 'good'
  if (ratio >= 0.55) return 'fair'
  return 'poor'
}
</script>

<template>
  <!-- Top to bottom: ISBAR (the record), Jefferson (the dialogue), then the summary. -->
  <div class="isbar-jse-report">
    <section class="report-block" data-block="isbar">
      <header class="block-head">
        <RadarChart :axes="isbarAxes" class="block-radar" />
        <div class="block-score">
          <p class="track-label">📋 ISBAR 交班紀錄</p>
          <p class="isbar-total score" :class="band(isbar.total_score / 100)">
            {{ isbar.total_score }}<span class="score-max">/100</span>
          </p>
          <span class="level-badge" :class="band(isbar.total_score / 100)">{{ score.level_label }}</span>
        </div>
      </header>
      <div v-if="isbar.hallucination_flags.length" class="hallucination" role="alert">
        <p class="hallucination-title">⚠️ 紀錄中有對話與情境都沒有出現的內容，該項不計分</p>
        <ul>
          <li v-for="flag in isbar.hallucination_flags" :key="flag">{{ flag }}</li>
        </ul>
      </div>
      <ul class="rows">
        <li v-for="sec in ISBAR_SECTIONS" :key="sec.key" class="isbar-row">
          <span class="isbar-letter letter" :class="band(isbar[sec.key].score / 20)">{{ sec.key }}</span>
          <div class="row-body">
            <p class="row-head">
              <span class="row-label">{{ sec.label }}</span>
              <span class="row-score">{{ isbar[sec.key].score }} / 20</span>
            </p>
            <p class="row-feedback">{{ isbar[sec.key].feedback }}</p>
            <p v-if="isbar[sec.key].missing_elements.length" class="row-missing">
              遺漏：{{ isbar[sec.key].missing_elements.join('、') }}
            </p>
            <ul v-if="isbar[sec.key].evidence_quotes.length" class="quotes">
              <li v-for="q in isbar[sec.key].evidence_quotes" :key="q">「{{ q }}」</li>
            </ul>
          </div>
        </li>
      </ul>
    </section>

    <section class="report-block" data-block="jse">
      <header class="block-head">
        <RadarChart :axes="jseAxes" class="block-radar" />
        <div class="block-score">
          <p class="track-label">💬 Jefferson 同理心（對話）</p>
          <p class="jse-total score" :class="band(jse.total_score / 15)">
            {{ jse.total_score }}<span class="score-max">/15</span>
          </p>
        </div>
      </header>
      <ul class="rows">
        <li v-for="f in JSE_FACETS" :key="f.key" class="jse-row">
          <span class="letter" :class="band(jse[f.key].score / 5)">{{ jse[f.key].score }}</span>
          <div class="row-body">
            <p class="row-head">
              <span class="row-label">{{ f.label }}</span>
              <span class="row-score">{{ jse[f.key].score }} / 5</span>
            </p>
            <p class="row-feedback">{{ jse[f.key].feedback }}</p>
            <ul v-if="jse[f.key].positive_quotes.length" class="quotes positive">
              <li v-for="q in jse[f.key].positive_quotes" :key="q">👍「{{ q }}」</li>
            </ul>
            <ul v-if="jse[f.key].negative_quotes.length" class="quotes negative">
              <li v-for="q in jse[f.key].negative_quotes" :key="q">✋「{{ q }}」</li>
            </ul>
          </div>
        </li>
      </ul>
    </section>

    <section v-if="coaching" class="report-block coaching" data-block="coaching">
      <div class="coaching-box strengths">
        <p class="coaching-title">💪 本次亮點</p>
        <p>{{ coaching.strengths }}</p>
      </div>
      <div class="coaching-box improvements">
        <p class="coaching-title">🎯 下次優先改進</p>
        <p>{{ coaching.actionable_improvements }}</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.isbar-jse-report {
  display: flex;
  flex-direction: column;
  gap: 22px;
  margin-bottom: 22px;
}

.report-block {
  background: rgba(255, 255, 255, 0.85);
  border-radius: 20px;
  border: 1px solid rgba(203, 213, 225, 0.9);
  padding: 24px 28px;
  box-shadow: 0 14px 30px rgba(15, 23, 42, 0.06);
}

.block-head {
  display: flex;
  align-items: center;
  gap: 28px;
  margin-bottom: 18px;
}

.block-radar {
  width: 190px;
  height: 190px;
  flex-shrink: 0;
}

.block-score {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.track-label {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
  color: #475569;
}

.score {
  margin: 0;
  font-size: 52px;
  font-weight: 800;
  line-height: 1;
}

.score-max {
  font-size: 20px;
  font-weight: 600;
  color: #94a3b8;
}

.score.excellent { color: #16a34a; }
.score.good { color: #2563eb; }
.score.fair { color: #ca8a04; }
.score.poor { color: #dc2626; }

.level-badge {
  align-self: flex-start;
  padding: 6px 16px;
  border-radius: 9999px;
  color: #ffffff;
  font-size: 13px;
  font-weight: 700;
}

.level-badge.excellent { background: linear-gradient(135deg, #22c55e, #16a34a); }
.level-badge.good { background: linear-gradient(135deg, #3b82f6, #2563eb); }
.level-badge.fair { background: linear-gradient(135deg, #eab308, #ca8a04); }
.level-badge.poor { background: linear-gradient(135deg, #ef4444, #dc2626); }

.report-block.coaching {
  display: flex;
  gap: 18px;
  background: transparent;
  border: none;
  box-shadow: none;
  padding: 0;
}

.coaching-box {
  flex: 1;
  min-width: 0;
  background: #ffffff;
  border-radius: 14px;
  border: 1px solid #e2e8f0;
  padding: 18px 20px;
  line-height: 1.6;
  color: #334155;
}

.coaching-box p {
  margin: 0;
}

.coaching-box.strengths { border-left: 3px solid #22c55e; }
.coaching-box.improvements { border-left: 3px solid #f59e0b; }

.coaching-title {
  margin-bottom: 6px !important;
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
}

.hallucination {
  margin-bottom: 14px;
  padding: 12px 14px;
  border-radius: 10px;
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
  font-size: 14px;
}

.hallucination-title {
  margin: 0 0 4px;
  font-weight: 700;
}

.hallucination ul {
  margin: 0;
  padding-left: 18px;
}

.rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.isbar-row,
.jse-row {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 12px;
  border-radius: 10px;
  background: #f8fafc;
}

.letter {
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  font-weight: 800;
  color: #ffffff;
}

.letter.excellent { background: #22c55e; }
.letter.good { background: #3b82f6; }
.letter.fair { background: #eab308; }
.letter.poor { background: #ef4444; }

.row-body {
  flex: 1;
  min-width: 0;
}

.row-body p {
  margin: 0;
}

.row-head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.row-label {
  font-size: 14px;
  font-weight: 700;
  color: #0f172a;
}

.row-score {
  font-size: 14px;
  font-weight: 700;
  color: #475569;
  font-variant-numeric: tabular-nums;
}

.row-feedback {
  margin-top: 4px !important;
  font-size: 14px;
  line-height: 1.6;
  color: #334155;
}

.row-missing {
  margin-top: 4px !important;
  font-size: 13px;
  color: #b45309;
}

.quotes {
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
  font-size: 13px;
  line-height: 1.6;
  color: #64748b;
}

@media (max-width: 720px) {
  .block-head,
  .report-block.coaching {
    flex-direction: column;
  }
}
</style>
