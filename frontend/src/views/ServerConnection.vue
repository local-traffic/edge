<template>
  <div class="card flex flex-col gap-6">
    <h2 class="text-2xl font-bold">Server &amp; Remote Access</h2>

    <section class="bg-surface-card rounded p-4" data-testid="server-link">
      <h3 class="text-lg font-semibold mb-2">localtraffic.live server</h3>
      <p v-if="!serverLink.is_reporting_enabled" class="text-surface-500">
        Server reporting is switched off for this run (<code>--no_server_reporting</code>).
      </p>
      <template v-else>
        <div class="flex items-center gap-2 mb-3">
          <Tag :value="statusLabel" :severity="statusSeverity" data-testid="server-status" />
          <span v-if="serverLink.is_paired" class="text-surface-600">
            {{ serverLink.device_name }} · owner {{ serverLink.owner_name }} · {{ serverLink.server_url }}
          </span>
        </div>
        <dl v-if="serverLink.is_paired" class="grid grid-cols-[12rem_1fr] gap-y-1 text-sm mb-3">
          <dt class="text-surface-500">Device id</dt><dd><code>{{ serverLink.device_id }}</code></dd>
          <dt class="text-surface-500">Last successful send</dt><dd>{{ formatTime(serverLink.last_sent_at) }}</dd>
          <dt class="text-surface-500">Counts waiting to be sent</dt><dd>{{ serverLink.queued_buckets }}</dd>
          <dt class="text-surface-500">Vehicles counted too late</dt><dd>{{ serverLink.late_event_count }}</dd>
        </dl>
        <Message v-if="serverLink.notice === 'format_deprecated'" severity="warn" class="mb-3">
          The server will stop accepting this software version soon: update the device.
        </Message>
        <Message v-if="serverLink.last_error" severity="error" class="mb-3">{{ serverLink.last_error }}</Message>

        <form v-if="!serverLink.is_paired" class="flex gap-2" @submit.prevent="pairDevice">
          <InputText v-model="pairingLink" placeholder="Pairing link or code from the website"
                     class="flex-1" data-testid="pairing-link" />
          <Button type="submit" label="Pair" :loading="isPairing" :disabled="!pairingLink.trim()" />
        </form>
        <p v-if="!serverLink.is_paired" class="text-sm text-surface-500 mt-2" data-testid="pairing-hint">
          Get a pairing link on localtraffic.live: sign in, open <strong>My devices</strong> and press
          <strong>Add device</strong>. The link is valid for 15 minutes.
        </p>
        <Button v-else label="Unpair" severity="danger" outlined @click="isUnpairDialogVisible = true" />
        <Message v-if="pairingError" severity="error" class="mt-3" data-testid="pairing-error">{{ pairingError }}</Message>
      </template>
    </section>

    <section class="bg-surface-card rounded p-4" data-testid="tailscale">
      <h3 class="text-lg font-semibold mb-2">Tailscale remote access</h3>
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

    <Dialog v-model:visible="isUnpairDialogVisible" header="Unpair this device?" modal :style="{ width: '28rem' }">
      <p class="mb-4">
        Counts not sent yet are dropped. Everything already on the server stays with the owner, who can delete it there.
      </p>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" severity="secondary" text @click="isUnpairDialogVisible = false" />
        <Button label="Unpair" severity="danger" @click="unpairDevice" />
      </div>
    </Dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import Button from 'primevue/button'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Password from 'primevue/password'
import Tag from 'primevue/tag'
import { streamAPI } from '../utils/api'

const STATUS_POLL_MS = 10000
const STATUS_LABELS = {
  not_paired: ['Not paired', 'secondary'],
  active: ['Reporting', 'success'],
  revoked: ['Removed or blocked on the server', 'warn'],
  update_needed: ['Update needed', 'warn']
}

const serverLink = ref({ is_reporting_enabled: true, is_paired: false, status: 'not_paired' })
const tailscale = ref({ is_installed: false })
const pairingLink = ref('')
const pairingError = ref('')
const isPairing = ref(false)
const isUnpairDialogVisible = ref(false)
const tailscaleAuthKey = ref('')
const tailscaleError = ref('')
const isConnectingTailscale = ref(false)
let statusPollTimer = null

const statusLabel = computed(() => (STATUS_LABELS[serverLink.value.status] || [serverLink.value.status])[0])
const statusSeverity = computed(() => (STATUS_LABELS[serverLink.value.status] || [null, 'secondary'])[1])

const errorMessageOf = (requestError) => requestError.response?.data?.error || requestError.message

const formatTime = (utcTimestamp) => (utcTimestamp ? new Date(utcTimestamp).toLocaleString() : '—')

const loadStatus = async () => {
  serverLink.value = (await streamAPI.getServerLink()).data
  tailscale.value = (await streamAPI.getTailscaleStatus()).data
}

const pairDevice = async () => {
  isPairing.value = true
  pairingError.value = ''
  try {
    await streamAPI.pairWithServer(pairingLink.value.trim())
    pairingLink.value = ''
    await loadStatus()
  } catch (requestError) {
    pairingError.value = errorMessageOf(requestError)
  } finally {
    isPairing.value = false
  }
}

const unpairDevice = async () => {
  isUnpairDialogVisible.value = false
  await streamAPI.unpairFromServer()
  await loadStatus()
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
