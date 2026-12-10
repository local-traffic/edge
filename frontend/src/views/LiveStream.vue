<template>
  <div class="card">
    <SidebarLayout>
      <template #sidebar>
        <SidebarPanel title="Threshold">
            <ThresholdSlider
                v-model="threshold"
                @update:model-value="updateThreshold"
              />
            </SidebarPanel>
        <SidebarPanel title="Performance">
          <PerformanceMetrics :metrics="metrics" />
        </SidebarPanel>
        <SidebarPanel title="Config">
          <ConfigInfo :config="processingConfig" />
        </SidebarPanel>
        <AppVersion />
      </template>

      <template #content>
        <VideoCanvas :stream-url="videoFeedUrl" :zones="zones" />

        <div class="mt-4">
          <EventList
            :events="events"
            :is-stream-disconnected="isEventStreamDisconnected"
            :error="eventsError"
          />
        </div>
      </template>
    </SidebarLayout>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useZones } from '../composables/useZones'
import { useMetrics } from '../composables/useMetrics'
import { useEvents } from '../composables/useEvents'
import { streamAPI } from '../utils/api'
import SidebarLayout from '../components/layout/SidebarLayout.vue'
import SidebarPanel from '../components/layout/SidebarPanel.vue'
import VideoCanvas from '../components/stream/VideoCanvas.vue'
import PerformanceMetrics from '../components/stream/PerformanceMetrics.vue'
import ThresholdSlider from '../components/detector/ThresholdSlider.vue'
import EventList from '../components/stream/EventList.vue'
import AppVersion from '../components/stream/AppVersion.vue'
import ConfigInfo from '../components/stream/ConfigInfo.vue'

const { zones, fetchZones } = useZones()

const {
  metrics,
  startPolling,
  stopPolling
} = useMetrics()

const {
  events,
  isStreamDisconnected: isEventStreamDisconnected,
  error: eventsError,
  start: startEvents,
  stop: stopEvents
} = useEvents(50)

const threshold = ref(0.3)
const processingConfig = ref({})

const videoFeedUrl = computed(() => streamAPI.getVideoFeedUrl())

async function updateThreshold(value) {
  threshold.value = value
  try {
    await streamAPI.updateThreshold(value)
  } catch (err) {
    console.error('Failed to save threshold:', err)
  }
}

async function loadThreshold() {
  try {
    const res = await streamAPI.getThreshold()
    if (res.data.threshold !== undefined) {
      threshold.value = res.data.threshold
    }
  } catch (err) {
    console.warn('Could not load threshold:', err)
  }
}

async function loadConfig() {
  try {
    const res = await streamAPI.getConfig()
    processingConfig.value = res.data
  } catch (err) {
    console.warn('Could not load config:', err)
  }
}

onMounted(async () => {
  await fetchZones()
  loadThreshold()
  loadConfig()
  startPolling(500)
  startEvents()
})

onUnmounted(() => {
  stopPolling()
  stopEvents()
})
</script>

<style scoped>
/* No custom CSS needed - using Tailwind utilities */
</style>
