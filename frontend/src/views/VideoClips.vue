<template>
  <div class="card flex flex-col gap-6">
    <h2 class="text-2xl font-bold">Video Clips</h2>

    <img :src="streamAPI.getVideoFeedUrl()" alt="Live camera" class="w-full max-w-5xl rounded" />

    <div class="flex flex-wrap gap-3">
      <Button
        v-for="(clipSeconds, clipIndex) in clipLengthsSeconds"
        :key="clipIndex"
        :label="`Save last ${clipSeconds} s`"
        icon="pi pi-save"
        :loading="savingSeconds === clipSeconds"
        :disabled="savingSeconds !== null"
        @click="saveClip(clipSeconds)"
      />
    </div>

    <Message v-if="message" :severity="messageSeverity" :closable="true" @close="message = null">
      {{ message }}
    </Message>

    <section class="bg-surface-card rounded p-4">
      <h3 class="text-lg font-semibold mb-2">Saved clips</h3>
      <p class="text-sm text-surface-500 mb-3">The newest {{ savedClipLimit }} are kept, saving another one deletes the oldest.</p>
      <DataTable :value="savedClips" stripedRows size="small" data-testid="saved-clips">
        <Column field="filename" header="Clip">
          <template #body="{ data }">
            <a :href="streamAPI.getClipDownloadUrl(data.filename)" download class="text-primary">{{ data.filename }}</a>
          </template>
        </Column>
        <Column field="saved_at" header="Saved" />
        <Column field="size_bytes" header="Size">
          <template #body="{ data }">{{ (data.size_bytes / 1e6).toFixed(1) }} MB</template>
        </Column>
        <template #empty>No clips saved yet.</template>
      </DataTable>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { streamAPI } from '../utils/api'
import Button from 'primevue/button'
import Message from 'primevue/message'
import DataTable from 'primevue/datatable'
import Column from 'primevue/column'

const bufferSeconds = ref(0)
const savedClips = ref([])
const savedClipLimit = ref(0)
const savingSeconds = ref(null)
const message = ref(null)
const messageSeverity = ref('info')

const clipLengthsSeconds = computed(() =>
  bufferSeconds.value ? [1, 2, 3].map(divisor => Number((bufferSeconds.value / divisor).toFixed(1))) : []
)

async function loadClips() {
  try {
    const clipsResponse = await streamAPI.getClips()
    bufferSeconds.value = clipsResponse.data.buffer_seconds
    savedClips.value = clipsResponse.data.clips
    savedClipLimit.value = clipsResponse.data.saved_clip_limit
  } catch (err) {
    message.value = err.response?.data?.error || 'Failed to load clips'
    messageSeverity.value = 'error'
  }
}

async function saveClip(clipSeconds) {
  savingSeconds.value = clipSeconds
  message.value = null
  try {
    const saveResponse = await streamAPI.saveClip(clipSeconds)
    message.value = `Saved ${saveResponse.data.filename} (${saveResponse.data.duration} s)`
    messageSeverity.value = 'success'
    await loadClips()
  } catch (err) {
    message.value = err.response?.data?.error || 'Failed to save clip'
    messageSeverity.value = 'error'
  } finally {
    savingSeconds.value = null
  }
}

onMounted(loadClips)
</script>
