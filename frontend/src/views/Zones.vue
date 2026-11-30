<template>
  <div class="card">
    <Message v-if="error" severity="error" :closable="false" class="mb-4">
      {{ error }}
    </Message>

    <SidebarLayout>
      <template #sidebar>
        <Toolbar
          :active-mode="currentMode"
          @mode-change="handleModeChange"
        />

        <SidebarPanel title="Zones">
          <ZoneList
            :zones="zones"
            :selected-zone="selectedZone"
            :editing-zone-id="editingZoneId"
            @select="handleZoneSelect"
            @delete="handleZoneDelete"
            @edit="handleZoneSelect"
            @update="handleZoneUpdate"
            @stopEdit="handleStopEdit"
          />
        </SidebarPanel>

        <CameraControls
            :active="currentMode === 'af_window'"
            @ret-afwindow="handleSetAFWindow"
            @reset-afwindow="handleResetAFWindow"
          />
      </template>

      <template #content>
        <ZoneEditor
          :stream-url="videoFeedUrl"
          :zones="zones"
          :mode="currentMode"
          :editing-zone-id="editingZoneId"
          :selected-zone="selectedZone"
          :af-window="afWindow"
          @zone-created="handleZoneCreated"
          @zone-updated="handleZoneUpdated"
          @zone-deleted="handleZoneDeleted"
          @zone-selected="handleZoneSelect"
          @af-window-created="handleAFWindowCreated"
        />
      </template>
    </SidebarLayout>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useZones } from '../composables/useZones'
import { streamAPI } from '../utils/api'
import Message from 'primevue/message'
import SidebarLayout from '../components/layout/SidebarLayout.vue'
import SidebarPanel from '../components/layout/SidebarPanel.vue'
import ZoneEditor from '../components/stream/ZoneEditor.vue'
import Toolbar from '../components/stream/Toolbar.vue'
import ZoneList from '../components/stream/ZoneList.vue'
import CameraControls from '../components/stream/CameraControls.vue'

const {
  zones,
  selectedZone,
  error,
  editingZoneId,
  fetchZones,
  createZone,
  updateZone,
  deleteZone,
  startEditingZone,
  stopEditingZone,
  scheduleAutoSave
} = useZones()

const currentMode = ref('view')

const afWindow = ref(null)

const videoFeedUrl = computed(() => streamAPI.getVideoFeedUrl())

async function handleZoneCreated(zone) {
  const success = await createZone(zone)
  if (success) {
    currentMode.value = 'view'
    startEditingZone(zone.name)
  }
}

async function handleZoneUpdated(name, data) {
  await updateZone(name, data)
}

async function handleZoneDeleted(name) {
  await deleteZone(name)
}

function handleZoneDelete(name) {
  if (confirm(`Are you sure you want to delete zone "${name}"?`)) {
    deleteZone(name)
  }
}

function handleZoneSelect(zoneName) {
  if (editingZoneId.value && editingZoneId.value !== zoneName) {
    stopEditingZone()
  }
  startEditingZone(zoneName)
  currentMode.value = 'view'
}

function handleZoneUpdate(zone) {
  scheduleAutoSave(zone)
}

function handleStopEdit() {
  stopEditingZone()
}

function handleModeChange(mode) {
  currentMode.value = mode
  if (editingZoneId.value && (mode === 'line' || mode === 'polygon')) {
    stopEditingZone()
  }
}

function handleSetAFWindow() {
  currentMode.value = 'af_window'
  stopEditingZone()
}

async function handleResetAFWindow() {
  try {
    await streamAPI.resetCameraAutofocus()
    afWindow.value = null
  } catch (err) {
    console.error(err)
    afWindow.value = null
  }
}

async function handleAFWindowCreated(window) {
  try {
    // window is [x, y, w, h] normalized
    await streamAPI.updateCameraSettings({ af_window: window })
  } catch (err) {
    console.error(err)
  }
  // Always update local state to show the window
  afWindow.value = window
  currentMode.value = 'view'
}

async function checkCameraSupport() {
  try {
    const res = await streamAPI.getCameraSettings()
    if (res.data.af_window) {
      afWindow.value = res.data.af_window
    }
  } catch (err) {
    console.warn('Could not check camera settings:', err)
  }
}

onMounted(async () => {
  await fetchZones()
  checkCameraSupport()
})
</script>
