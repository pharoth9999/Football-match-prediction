<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ name: string }>()
// Original shirt markers identify the teams when licensed crest artwork is unavailable.
const kits: Record<string, [string, string, string?]> = {
  Arsenal: ['#dc303f', '#fff'],
  Everton: ['#2846a7', '#2846a7'],
  Brighton: ['#fff', '#286ab4', '#286ab4'],
  Liverpool: ['#b82c3d', '#b82c3d'],
  Chelsea: ['#224fab', '#224fab'],
  Newcastle: ['#fff', '#282932', '#282932'],
  'Aston Villa': ['#87334f', '#a6cee5'],
  Tottenham: ['#fff', '#fff'],
  Fulham: ['#fff', '#292a30'],
  'Manchester City': ['#8dc5e5', '#8dc5e5'],
}
const kit = computed(() => kits[props.name] ?? ['#dadbe1', '#dadbe1'])
</script>
<template>
  <span class="team">
    <svg viewBox="0 0 36 36" aria-hidden="true">
      <path d="m12 5-6 2-5 8 6 4 3-4v16h16V15l3 4 6-4-5-8-6-2q-6 4-12 0Z" :fill="kit[0]" stroke="#37273c" stroke-opacity=".38"/>
      <path d="m12 5-6 2-5 8 6 4 3-4Zm12 0 6 2 5 8-6 4-3-4Z" :fill="kit[1]" stroke="#37273c" stroke-opacity=".27"/>
      <path v-if="kit[2]" d="M12 8v22m6-20v20m6-22v22" :stroke="kit[2]" stroke-width="3"/>
      <path d="M12 5q6 8 12 0" fill="none" stroke="#342039" stroke-opacity=".7" stroke-width="1.7"/>
    </svg>
    <span class="team-name">{{ name }}</span>
  </span>
</template>
