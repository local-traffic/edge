<template>
  <div class="flex flex-col gap-3 text-sm" data-testid="detection-storage">
    <label for="max-stored-detections" class="font-medium">Maximum stored detections</label>
    <div class="flex gap-2">
      <InputNumber v-model="maxStoredDetections" inputId="max-stored-detections" :min="1" :useGrouping="false" class="w-full" />
      <Button label="Save" size="small" :loading="saving" @click="saveMaxStoredDetections" />
    </div>
    <div v-if="storage" class="space-y-1">
      <div class="flex justify-between">
        <span class="text-surface-500">Stored:</span>
        <span>{{ storage.stored_detections }}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-surface-500">Fit in half of free space:</span>
        <span>{{ storage.detections_fitting_in_free_space_share ?? '–' }}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-surface-500">Kept at most:</span>
        <span class="font-medium" data-testid="effective-max-stored-detections">{{ storage.effective_max_stored_detections }}</span>
      </div>
      <div class="flex justify-between">
        <span class="text-surface-500">Free space:</span>
        <span>{{ (storage.free_bytes / 1e9).toFixed(1) }} GB</span>
      </div>
      <p class="text-surface-500">
        The oldest detections are deleted beyond the smaller of the setting and what fits in half of the
        space free for them<span v-if="storage.newest_detection_bytes">
        ({{ (storage.newest_detection_bytes / 1e3).toFixed(0) }} KB per detection)</span>.
      </p>
    </div>
    <Message v-if="errorMessage" severity="error" :closable="true" @close="errorMessage = null">
      {{ errorMessage }}
    </Message>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { streamAPI } from '../../utils/api'
import Button from 'primevue/button'
import InputNumber from 'primevue/inputnumber'
import Message from 'primevue/message'

const emit = defineEmits(['detections-deleted'])

const storage = ref(null)
const maxStoredDetections = ref(null)
const saving = ref(false)
const errorMessage = ref(null)

function showStorage(storageResponse) {
  storage.value = storageResponse.data
  maxStoredDetections.value = storageResponse.data.max_stored_detections
}

async function loadStorage() {
  try {
    showStorage(await streamAPI.getDetectionStorage())
  } catch (err) {
    errorMessage.value = err.response?.data?.error || 'Failed to load detection storage'
  }
}

async function saveMaxStoredDetections() {
  saving.value = true
  errorMessage.value = null
  const storedBeforeSave = storage.value?.stored_detections
  try {
    showStorage(await streamAPI.updateMaxStoredDetections(maxStoredDetections.value))
    if (storage.value.stored_detections !== storedBeforeSave) {
      emit('detections-deleted')
    }
  } catch (err) {
    errorMessage.value = err.response?.data?.error || 'Failed to save the maximum'
  } finally {
    saving.value = false
  }
}

onMounted(loadStorage)
</script>
