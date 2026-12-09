<template>
  <svg
    class="absolute inset-0 w-full h-full pointer-events-none"
    :viewBox="`0 0 ${metadata.frame.width} ${metadata.frame.height}`"
    preserveAspectRatio="none"
    data-testid="track-overlay"
  >
    <polyline
      :points="trackPoints.map((point) => `${point.x},${point.y}`).join(' ')"
      fill="none" stroke="yellow" stroke-width="2" vector-effect="non-scaling-stroke"
    />
    <circle
      v-for="(point, pointIndex) in trackPoints" :key="pointIndex"
      :cx="point.x" :cy="point.y" :r="dotRadius" fill="yellow"
    />
    <rect
      v-bind="boxAttributes(metadata.object.bounding_box)"
      fill="none" stroke="lime" stroke-width="2" vector-effect="non-scaling-stroke"
    />
    <template v-if="selectedPoint">
      <rect
        v-bind="boxAttributes(selectedPoint.box)"
        fill="none" stroke="magenta" stroke-width="2" vector-effect="non-scaling-stroke"
      />
      <text
        :x="selectedPoint.box[0]" :y="selectedPoint.box[1] - dotRadius"
        :font-size="labelFontSize" fill="magenta" stroke="black" stroke-width="0.5"
      >{{ selectedPoint.class }} {{ selectedPoint.conf }}</text>
    </template>
  </svg>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  metadata: { type: Object, required: true },
  selectedPointIndex: { type: Number, default: null }
})

const trackPoints = computed(() => props.metadata.trajectory?.points || [])
// points stored before boxes were recorded have no box to show
const selectedPoint = computed(() => trackPoints.value[props.selectedPointIndex]?.box ? trackPoints.value[props.selectedPointIndex] : null)
const dotRadius = computed(() => props.metadata.frame.width / 300)
const labelFontSize = computed(() => props.metadata.frame.width / 60)

function boxAttributes([x1, y1, x2, y2]) {
  return { x: x1, y: y1, width: x2 - x1, height: y2 - y1 }
}
</script>
