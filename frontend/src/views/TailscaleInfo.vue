<template>
  <div class="card flex flex-col gap-6">
    <h2 class="text-2xl font-bold">Tailscale info</h2>

    <section class="bg-surface-card rounded p-4" data-testid="tailscale">
      <p v-if="!tailscale.is_installed" class="text-surface-500">Tailscale is not installed on this device.</p>
      <template v-else>
        <div class="flex items-center gap-2 mb-3">
          <Tag :value="tailscale.is_connected ? 'Connected' : 'Not connected'"
               :severity="tailscale.is_connected ? 'success' : 'secondary'" />
          <span v-if="tailscale.is_connected" class="text-surface-600">
            {{ tailscale.hostname }} · {{ tailscale.ip }} · {{ tailscale.tailnet }}
          </span>
        </div>
        <form v-if="!tailscale.is_connected" class="flex gap-2" @submit.prevent="connectTailscale">
          <Password v-model="tailscaleAuthKey" :feedback="false" placeholder="Auth key (tskey-…) of your tailnet"
                    class="flex-1" inputClass="w-full" />
          <Button type="submit" label="Connect" :loading="isConnectingTailscale" :disabled="!tailscaleAuthKey.trim()" />
        </form>
        <Button v-else label="Disconnect" severity="secondary" outlined @click="disconnectTailscale" />
        <Message v-if="tailscaleError" severity="error" class="mt-3">{{ tailscaleError }}</Message>
      </template>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import Button from 'primevue/button'
import Message from 'primevue/message'
import Password from 'primevue/password'
import Tag from 'primevue/tag'
import { streamAPI } from '../utils/api'

const STATUS_POLL_MS = 10000

const tailscale = ref({ is_installed: false })
const tailscaleAuthKey = ref('')
const tailscaleError = ref('')
const isConnectingTailscale = ref(false)
let statusPollTimer = null

const errorMessageOf = (requestError) => requestError.response?.data?.error || requestError.message

const loadStatus = async () => {
  tailscale.value = (await streamAPI.getTailscaleStatus()).data
}

const connectTailscale = async () => {
  isConnectingTailscale.value = true
  tailscaleError.value = ''
  try {
    tailscale.value = (await streamAPI.connectTailscale(tailscaleAuthKey.value.trim())).data
    tailscaleAuthKey.value = ''
  } catch (requestError) {
    tailscaleError.value = errorMessageOf(requestError)
  } finally {
    isConnectingTailscale.value = false
  }
}

const disconnectTailscale = async () => {
  tailscaleError.value = ''
  try {
    tailscale.value = (await streamAPI.disconnectTailscale()).data
  } catch (requestError) {
    tailscaleError.value = errorMessageOf(requestError)
  }
}

onMounted(() => {
  loadStatus()
  statusPollTimer = setInterval(loadStatus, STATUS_POLL_MS)
})

onUnmounted(() => clearInterval(statusPollTimer))
</script>
