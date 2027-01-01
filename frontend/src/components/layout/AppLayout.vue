<template>
  <component :is="isMobile ? MobileLayout : MainLayout" />
</template>

<script setup lang="ts">
import MainLayout from './MainLayout.vue'
import MobileLayout from './MobileLayout.vue'
import { useDevice } from '@/composables/useDevice'

const { isMobile } = useDevice()
</script>
