<script setup>
import { ref } from 'vue';
import AppMenuItem from './AppMenuItem.vue';

const model = ref([
    {
        label: 'Pages',
        icon: 'pi pi-fw pi-briefcase',
        path: '/pages',
        items: [
            {
                label: 'Live View',
                icon: 'pi pi-fw pi-home',
                to: '/stream'
            },
            {
                label: 'Detections',
                icon: 'pi pi-fw pi-car',
                to: '/detections'
            },
            {
                label: 'Tracks analysis',
                icon: 'pi pi-fw pi-map',
                to: '/tracks'
            },
            {
                label: 'Statistics',
                icon: 'pi pi-fw pi-chart-bar',
                to: '/statistics'
            }
        ]
    },
     {
        label: 'Setting',
        icon: 'pi pi-fw pi-briefcase',
         items: [
            {
                label: 'Zones',
                icon: 'pi pi-fw pi-pencil',
                to: '/zones'
            },
            {
                label: 'Camera Perspective & Speed Calibration',
                icon: 'pi pi-fw pi-globe',
                to: '/calibration'
            },
            {
                label: 'Noise Measurement',
                icon: 'pi pi-fw pi-microphone',
                to: '/noise'
            },
            {
                label: 'localtraffic.live',
                icon: 'pi pi-fw pi-cloud-upload',
                to: '/server'
            }
        ]
    },
    {
        label: 'Development',
        items: [
            {
                label: 'Video Clips',
                icon: 'pi pi-fw pi-video',
                to: '/clips'
            },
            {
                label: 'Tailscale info',
                icon: 'pi pi-fw pi-sitemap',
                to: '/tailscale'
            }
        ]
    },
    {
        label: 'Other',
        items: [
            {
                label: 'About',
                icon: 'pi pi-fw pi-info-circle',
                to: '/about'
            }
        ]
    }
]);
</script>

<template>
    <ul class="layout-menu">
        <template v-for="(item, i) in model" :key="item">
            <app-menu-item v-if="!item.separator" :item="item" :index="i"></app-menu-item>
            <li v-if="item.separator" class="menu-separator"></li>
        </template>
    </ul>
</template>

<style lang="scss" scoped></style>
