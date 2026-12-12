<script setup lang="ts">
import { computed } from 'vue'

export interface RadarAxis {
  label: string
  value: number
  max: number
}

// Generic over the axis count: five legacy dimensions draw a pentagon, the three
// JSE facets a triangle. Each axis carries its own max so 0-100 and 1-5 both work.
const props = defineProps<{
  axes: RadarAxis[]
}>()

const cx = 100
const cy = 100
const radius = 70

const n = computed(() => props.axes.length)

function vertexAt(index: number, scale: number): { x: number; y: number } {
  // Evenly spaced vertices, starting from the top (-90 degrees)
  const angle = ((2 * Math.PI) / n.value) * index - Math.PI / 2
  return {
    x: cx + radius * scale * Math.cos(angle),
    y: cy + radius * scale * Math.sin(angle),
  }
}

function polygonPath(scale: number): string {
  const points = Array.from({ length: n.value }, (_, i) => {
    const v = vertexAt(i, scale)
    return `${v.x},${v.y}`
  })
  return `M${points.join('L')}Z`
}

const gridLevels = [0.25, 0.5, 0.75, 1.0]

const axisLines = computed(() =>
  Array.from({ length: n.value }, (_, i) => {
    const v = vertexAt(i, 1)
    return { x1: cx, y1: cy, x2: v.x, y2: v.y }
  }),
)

const dataPoints = computed(() =>
  props.axes.map((axis, i) => {
    const ratio = axis.value / axis.max
    const v = vertexAt(i, ratio)
    return { x: v.x, y: v.y, strong: ratio >= 0.8, key: axis.label }
  }),
)

const dataPath = computed(() => `M${dataPoints.value.map((p) => `${p.x},${p.y}`).join('L')}Z`)

const labelPositions = computed(() =>
  props.axes.map((axis, i) => {
    const v = vertexAt(i, 1.22)
    return { x: v.x, y: v.y, text: axis.label }
  }),
)
</script>

<template>
  <svg viewBox="0 0 200 200" class="radar-chart" xmlns="http://www.w3.org/2000/svg">
    <!-- Grid polygons -->
    <path
      v-for="level in gridLevels"
      :key="level"
      :d="polygonPath(level)"
      fill="none"
      :stroke="level % 0.5 === 0 ? '#e2e8f0' : '#f1f5f9'"
      stroke-width="0.8"
    />

    <!-- Axis lines -->
    <line
      v-for="(line, i) in axisLines"
      :key="'axis-' + i"
      :x1="line.x1"
      :y1="line.y1"
      :x2="line.x2"
      :y2="line.y2"
      stroke="#e2e8f0"
      stroke-width="0.6"
    />

    <!-- Data polygon -->
    <path :d="dataPath" fill="rgba(37,99,235,0.08)" stroke="#2563eb" stroke-width="1.5" />

    <!-- Data points -->
    <circle
      v-for="pt in dataPoints"
      :key="pt.key"
      :cx="pt.x"
      :cy="pt.y"
      r="4"
      :fill="pt.strong ? '#2563eb' : '#eab308'"
      stroke="#fff"
      stroke-width="1"
    />

    <!-- Labels -->
    <text
      v-for="(lbl, i) in labelPositions"
      :key="'label-' + i"
      :x="lbl.x"
      :y="lbl.y"
      text-anchor="middle"
      dominant-baseline="central"
      class="radar-label"
    >
      {{ lbl.text }}
    </text>
  </svg>
</template>

<style scoped>
.radar-chart {
  width: 100%;
  max-width: 200px;
  height: auto;
}

.radar-label {
  font-size: 7px;
  fill: #64748b;
  font-weight: 500;
}
</style>
