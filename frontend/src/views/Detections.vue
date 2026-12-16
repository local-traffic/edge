<template>
  <div class="card">
    <Message v-if="error" severity="error" :closable="false">
      {{ error }}
    </Message>
    <Message v-if="trackError" severity="error" :closable="false">
      {{ trackError }}
    </Message>
    <Message v-if="missingDetectionNotice" severity="warn" :closable="false">
      {{ missingDetectionNotice }}
    </Message>

    <SidebarLayout>
      <template #sidebar>
        <SidebarPanel title="Filters">
          <div class="flex flex-col gap-4">
            <div>
              <label class="block text-sm font-medium mb-2">Class</label>
              <Select
                v-model="classFilter"
                :options="classOptions"
                optionLabel="label"
                optionValue="value"
                placeholder="All classes"
                class="w-full"
                showClear
              />
            </div>
            <div>
              <label class="block text-sm font-medium mb-2">Zone</label>
              <Select
                v-model="zoneFilter"
                :options="zoneOptions"
                optionLabel="label"
                optionValue="value"
                placeholder="All zones"
                class="w-full"
                showClear
              />
            </div>
            <Button
              label="Apply Filters"
              icon="pi pi-filter"
              @click="loadDetections()"
              :loading="loading"
              class="w-full"
            />
          </div>
        </SidebarPanel>

        <SidebarPanel v-if="selectedDetection" title="Selected Detection">
          <div class="text-sm space-y-2">
            <div class="flex justify-between">
              <span class="text-surface-500">Index:</span>
              <span>{{ selectedDetection.index }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-surface-500">Class:</span>
              <Tag :value="selectedDetection.class_name" severity="info" />
            </div>
            <div class="flex justify-between">
              <span class="text-surface-500">Day:</span>
              <span>{{ formatDetectionDay(selectedDetection) }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-surface-500">Time:</span>
              <span>{{ formatDetectionTime(selectedDetection) }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-surface-500">Event:</span>
              <span>{{ formatEventType(selectedDetection.event_type) }}</span>
            </div>
            <div v-if="trackMetadata?.event?.direction" class="flex justify-between">
              <span class="text-surface-500">Direction:</span>
              <Tag :value="trackMetadata.event.direction.toUpperCase()" data-testid="detection-direction" />
            </div>
            <div class="flex justify-between">
              <span class="text-surface-500">Zone:</span>
              <span>{{ selectedDetection.zone_name }}</span>
            </div>
            <div class="flex justify-between">
              <span class="text-surface-500">ID:</span>
              <span>{{ selectedDetection.id }}</span>
            </div>
          </div>
        </SidebarPanel>

        <SidebarPanel title="Track">
          <div class="flex flex-col gap-3 text-sm" data-testid="track-panel">
            <div class="flex items-center gap-2">
              <Checkbox v-model="showTrack" inputId="show-track" :binary="true" />
              <label for="show-track" class="cursor-pointer">Show track</label>
            </div>
            <template v-if="trackPoints.length">
              <label for="track-frame-slider">
                Frame {{ selectedPointIndex + 1 }} / {{ trackPoints.length }}
                <span v-if="selectedTrackPoint?.class">· {{ selectedTrackPoint.class }} {{ selectedTrackPoint.conf }}</span>
              </label>
              <Slider
                id="track-frame-slider"
                v-model="selectedPointIndex"
                :min="0"
                :max="trackPoints.length - 1"
                :disabled="!showTrack"
              />
              <span class="text-surface-500">
                {{ trackMetadata.trajectory.is_complete ? 'Whole track' : 'Track up to the event' }}
              </span>
              <span v-for="(frameCount, className) in frameCountsByClass" :key="className">
                {{ className }}: {{ frameCount }} frames
              </span>
            </template>
            <span v-else-if="trackMetadata" class="text-surface-500">No track stored</span>
          </div>
        </SidebarPanel>

        <SidebarPanel title="Storage">
          <DetectionStoragePanel @detections-deleted="loadDetections()" />
        </SidebarPanel>
        <SidebarPanel title="Detection debug">
          <div class="flex flex-col gap-4">
            <div class="flex items-center gap-2">
              <Checkbox
                v-model="showDetections"
                inputId="show-detections"
                :binary="true"
              />
              <label for="show-detections" class="cursor-pointer">Show Detections</label>
            </div>
            <ThresholdSlider
              v-model="detectionThreshold"
              :disabled="!showDetections"
              :min="0.1"
              :max="1.0"
              :step="0.05"
            />
          </div>
        </SidebarPanel>
      </template>

      <template #content>
          <div v-if="loading" class="flex items-center justify-center h-64">
            <ProgressSpinner />
          </div>

        <div ref="thumbnailStripRef" class="relative">
        <div v-if="detections.length === 0" class=" justify-center h-64">
          <p>No detections found</p>
          <p class="text-sm">Try adjusting your filters or wait for new detections</p>
        </div>

         <div v-else class="flex gap-2">
            <div
              v-for="item in visibleThumbnails"
              :key="item.detection.id"
              class="w-20 cursor-pointer rounded-lg overflow-hidden border-2 transition-all hover:border-primary-500"
              :class="selectedDetection?.id === item.detection.id ? 'border-primary-500' : 'border-transparent'"
              @click="selectThumbnail(item)"
            >
              <img
                :src="getThumbnailUrl(item.detection)"
                :alt="item.detection.class_name"
                class="w-full aspect-square object-cover"
                loading="lazy"
              />
              <div class="bg-black/70 px-1 py-0.5">
                <span class="text-xs text-white truncate block">
                 {{ item.detection.index }} - {{ item.detection.class_name }}
                </span>
                <span class="text-xs text-white truncate block">
                 {{ formatDetectionDay(item.detection) }}
                </span>
                <span class="text-xs text-white truncate block">
                 {{ formatDetectionTime(item.detection) }}
                </span>
              </div>
            </div>
            <div v-if="loadingMore" class="absolute inset-0 flex items-center justify-center">
              <ProgressSpinner style="width: 24px; height: 24px" />
            </div>
          </div>
        </div>

        <NavigationControls
          :current-index="currentIndex"
          :total-images="totalImages"
          :disabled="loading"
          @select="goToImage"
          class="max-w-full h-auto p-4"
        >
          <div class="flex items-center gap-2">
            <Checkbox v-model="isNewestFirst" inputId="newest-first" :binary="true" @change="loadDetections()" />
            <label for="newest-first" class="cursor-pointer">Latest first</label>
          </div>
        </NavigationControls>

          <!-- Selected image viewer (below thumbnails) -->
          <div v-if="selectedDetection" class="border border-green-500 bg-gray-100">
            <div class="relative inline-block">
              <Image :src="selectedImageUrl" alt="Image" imageClass="max-w-full h-auto block" @error="handleImageError" />
              <TrackOverlay v-if="showTrack && trackMetadata" :metadata="trackMetadata" :selected-point-index="selectedPointIndex" />
            </div>
          </div>

          <!-- Placeholder when nothing selected -->
          <div v-else class="flex-1 flex items-center justify-center text-surface-500">
            <p>Select a detection to view</p>
          </div>

      </template>
    </SidebarLayout>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { streamAPI } from '../utils/api'
import Message from 'primevue/message'
import Button from 'primevue/button'
import Select from 'primevue/select'
import Tag from 'primevue/tag'
import Image from 'primevue/image'
import Checkbox from 'primevue/checkbox'
import Slider from 'primevue/slider'
import ProgressSpinner from 'primevue/progressspinner'
import SidebarLayout from '../components/layout/SidebarLayout.vue'
import SidebarPanel from '../components/layout/SidebarPanel.vue'
import NavigationControls from '../components/detector/NavigationControls.vue'
import ThresholdSlider from '../components/detector/ThresholdSlider.vue'
import DetectionStoragePanel from '../components/detector/DetectionStoragePanel.vue'
import TrackOverlay from '../components/detector/TrackOverlay.vue'

const detections = ref([])
const availableClasses = ref([])
const availableZones = ref([])
const classFilter = ref(null)
const zoneFilter = ref(null)
const selectedDetection = ref(null)
const loading = ref(false)
const loadingMore = ref(false)
const error = ref(null)
const total = ref(0)
const pageOffset = ref(0)
const limit = ref(48)
const currentIndex = ref(0)
const thumbnailStripStartIndex = ref(0)
const showDetections = ref(false)
const detectionThreshold = ref(0.3)
const isNewestFirst = ref(true)
const showTrack = ref(true)
const trackMetadata = ref(null)
const trackError = ref(null)
const missingDetectionNotice = ref(null)
const route = useRoute()
const router = useRouter()
const selectedPointIndex = ref(0)
// match the w-20 / gap-2 tailwind classes of the thumbnail strip
const THUMBNAIL_WIDTH_REM = 5
const THUMBNAIL_GAP_REM = 0.5
const visibleThumbnailCount = ref(5)
const thumbnailStripRef = ref(null)
let thumbnailStripResizeObserver = null


const classOptions = computed(() => availableClasses.value.map(c => ({ label: c, value: c })))
const zoneOptions = computed(() => availableZones.value.map(z => ({ label: z, value: z })))
const selectedImageUrl = computed(() => {
  if (!selectedDetection.value || selectedDetection.value.index === undefined) return ''
  return streamAPI.getDetectionImageUrl(
    selectedDetection.value.index,
    showDetections.value,
    showDetections.value ? detectionThreshold.value : null
  )
})
const trackPoints = computed(() => trackMetadata.value?.trajectory?.points || [])
const selectedTrackPoint = computed(() => trackPoints.value[selectedPointIndex.value])
const frameCountsByClass = computed(() => {
  const frameCounts = {}
  for (const point of trackPoints.value.filter((point) => point.class)) {
    frameCounts[point.class] = (frameCounts[point.class] || 0) + 1
  }
  return frameCounts
})
const totalImages = computed(() => total.value)
const visibleThumbnails = computed(() => {
  const pageStart = thumbnailStripStartIndex.value - pageOffset.value
  if (pageStart < 0) return []
  return detections.value
    .slice(pageStart, pageStart + visibleThumbnailCount.value)
    .map((detection, i) => ({ offset: i, detection }))
})


function detectionQueryParams(offset) {
  const params = { limit: limit.value, offset, newest_first: isNewestFirst.value }
  if (classFilter.value) params.class_name = classFilter.value
  if (zoneFilter.value) params.zone_name = zoneFilter.value
  return params
}

// returns the position of wantedDetectionId in the whole list, null when it is not stored
async function loadDetections(wantedDetectionId = null) {
  loading.value = true
  error.value = null
  missingDetectionNotice.value = null
  pageOffset.value = 0
  currentIndex.value = 0
  thumbnailStripStartIndex.value = 0

  try {
    const queryParams = detectionQueryParams(0)
    if (wantedDetectionId) queryParams.detection = wantedDetectionId
    const response = await streamAPI.getDetections(queryParams)
    detections.value = response.data.detections || []
    total.value = response.data.total || 0
    availableClasses.value = response.data.classes || []
    availableZones.value = response.data.zones || []
    selectDetection(detections.value[0])
    return response.data.position
  } catch (err) {
    error.value = 'Failed to load detections'
    console.error('Error loading detections:', err)
  } finally {
    loading.value = false
  }
}

async function openStoredDetection(wantedDetectionId) {
  const position = await loadDetections(wantedDetectionId)
  if (Number.isInteger(position)) {
    await goToImage(position)
  } else if (position === null) {
    missingDetectionNotice.value = 'This detection is no longer stored, showing the latest one'
  }
}

function selectDetection(detection) {
  selectedDetection.value = detection
}

function selectThumbnail(thumbnail) {
  currentIndex.value = thumbnailStripStartIndex.value + thumbnail.offset
  selectDetection(thumbnail.detection)
}

async function goToImage(index) {
  if (index === currentIndex.value || loading.value) return
  if (index < 0 || index >= total.value) return

  currentIndex.value = index
  if (!isIndexInLoadedPage(index)) {
    await loadPageAround(index)
  }
  if (index !== currentIndex.value) return
  thumbnailStripStartIndex.value = index
  selectDetection(detections.value[index - pageOffset.value])
}

function isIndexInLoadedPage(index) {
  const lastNeededIndex = Math.min(index + visibleThumbnailCount.value, total.value) - 1
  return index >= pageOffset.value && lastNeededIndex < pageOffset.value + detections.value.length
}

async function loadPageAround(index) {
  loadingMore.value = true
  const pageStartIndex = Math.max(0, index - Math.floor(limit.value / 2))
  try {
    const response = await streamAPI.getDetections(detectionQueryParams(pageStartIndex))
    if (index !== currentIndex.value) return
    detections.value = response.data.detections || []
    pageOffset.value = pageStartIndex
    thumbnailStripStartIndex.value = index
  } catch (err) {
    console.error('Error loading detections:', err)
  } finally {
    loadingMore.value = false
  }
}

// the event happens between two track points; start the slider at the one closest in time
function indexOfPointClosestTo(points, eventTime) {
  let closestIndex = 0
  points.forEach((point, pointIndex) => {
    if (Math.abs(point.t - eventTime) < Math.abs(points[closestIndex].t - eventTime)) closestIndex = pointIndex
  })
  return closestIndex
}

// every call supersedes the ones still in flight; only the newest may show its result
let newestTrackRequestId = 0

async function loadTrackMetadata() {
  const trackRequestId = ++newestTrackRequestId
  trackMetadata.value = null
  trackError.value = null
  if (selectedDetection.value?.index === undefined) return
  let metadata
  try {
    metadata = (await streamAPI.getDetectionMetadata(selectedDetection.value.index)).data
  } catch (err) {
    if (trackRequestId !== newestTrackRequestId) return
    trackError.value = 'Failed to load the track of this detection'
    console.error('Error loading detection metadata:', err)
    return
  }
  if (trackRequestId !== newestTrackRequestId) return
  selectedPointIndex.value = indexOfPointClosestTo(metadata.trajectory?.points || [], metadata.event.timestamp_unix)
  trackMetadata.value = metadata
}

watch(selectedDetection, loadTrackMetadata)

// the address names the shown detection, so it can be shared like the Live View event link
watch(selectedDetection, (detection) => {
  if (!detection) return
  const shownDetectionId = `${detection.dir}/${detection.id}`
  if (route.query.detection === shownDetectionId) return
  router.replace({ query: { ...route.query, detection: shownDetectionId } })
})

function getThumbnailUrl(detection) {
  if (detection.index === undefined) return ''
  return streamAPI.getDetectionThumbnailUrl(detection.index)
}

function formatEventType(type) {
  if (!type) return ''
  return type.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())
}

// dir is "YYYYMMDD-zone", id is "HHMMSS.micro" (see snapshot_saver.generate_filename_base)
function formatDetectionDay(detection) {
  const [, year, month, day] = detection.dir.match(/^(\d{4})(\d{2})(\d{2})/) || []
  return year ? `${year}-${month}-${day}` : ''
}

function formatDetectionTime(detection) {
  const [, hours, minutes, seconds] = detection.id.match(/^(\d{2})(\d{2})(\d{2})/) || []
  return hours ? `${hours}:${minutes}:${seconds}` : ''
}

function handleImageError(e) {
  console.error('Failed to load image')
}

function updateVisibleThumbnailCount() {
  const remPx = parseFloat(getComputedStyle(document.documentElement).fontSize)
  const stripWidthRem = thumbnailStripRef.value.clientWidth / remPx
  visibleThumbnailCount.value = Math.max(1, Math.floor((stripWidthRem + THUMBNAIL_GAP_REM) / (THUMBNAIL_WIDTH_REM + THUMBNAIL_GAP_REM)))
}

onMounted(() => {
  thumbnailStripResizeObserver = new ResizeObserver(updateVisibleThumbnailCount)
  thumbnailStripResizeObserver.observe(thumbnailStripRef.value)
  if (route.query.detection) {
    openStoredDetection(route.query.detection)
  } else {
    loadDetections()
  }
})

onUnmounted(() => {
  thumbnailStripResizeObserver.disconnect()
})
</script>
