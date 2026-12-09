import { createRouter, createWebHistory } from 'vue-router'
import Detections from '../views/Detections.vue'
import LiveStream from '../views/LiveStream.vue'
import Statistics from '../views/Statistics.vue'
import TrackVisualizer from '../views/TrackVisualizer.vue'
import PerspectiveCalibration from '../views/PerspectiveCalibration.vue'
import StyleGuide from '../views/StyleGuide.vue'
import NoiseMeasurement from '../views/NoiseMeasurement.vue'
import ServerConnection from '../views/ServerConnection.vue'
import TailscaleInfo from '../views/TailscaleInfo.vue'
import About from '../views/About.vue'
import VideoClips from '../views/VideoClips.vue'
import Zones from '../views/Zones.vue'

import AppLayout from '../components/layout/AppLayout.vue';

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: AppLayout,
    
      children: [
      {
        path: '/',
        redirect: '/stream'
      },
      {
        path: '/detections',
        name: 'detections',
        component: Detections
      },
      {
        path: '/stream',
        name: 'stream',
        component: LiveStream
      },
      {
        path: '/tracks',
        name: 'tracks',
        component: TrackVisualizer
      },
      {
        path: '/statistics',
        name: 'statistics',
        component: Statistics
      },
      {
        path: '/calibration',
        name: 'calibration',
        component: PerspectiveCalibration
      },
      {
        path: '/noise',
        name: 'noise',
        component: NoiseMeasurement
      },
      {
        path: '/server',
        name: 'server',
        component: ServerConnection
      },
      {
        path: '/tailscale',
        name: 'tailscale',
        component: TailscaleInfo
      },
      {
        path: '/zones',
        name: 'zones',
        component: Zones
      },
      {
        path: '/clips',
        name: 'clips',
        component: VideoClips
      },
      {
        path: '/about',
        name: 'about',
        component: About
      },
      {
        path: '/style-guide',
        name: 'style-guide',
        component: StyleGuide
      }
      ]
    }
  ]
})

export default router
