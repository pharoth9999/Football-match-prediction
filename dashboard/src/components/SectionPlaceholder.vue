<script setup lang="ts">
defineProps<{ title: string; icon: 'shirt' | 'bars' | 'target' }>()
</script>
<template>
  <section class="placeholder" :aria-label="title">
    <h2>
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true">
        <path v-if="icon === 'shirt'" d="m8 3-4 2-3 5 4 2 2-3v12h10V9l2 3 4-2-3-5-4-2q-4 5-8 0Z"/>
        <path v-else-if="icon === 'bars'" d="M2 14h4v7H2zm8-5h4v12h-4zm8-6h4v18h-4z"/>
        <g v-else><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/></g>
      </svg>{{ title }}
    </h2>
  </section>
</template>
