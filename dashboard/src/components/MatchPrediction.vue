<script setup lang="ts">
import { computed } from 'vue'
import TeamName from './TeamName.vue'
import type { Prediction } from '@/types/prediction'

const props = defineProps<{ match: Prediction }>()
const date = new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', timeZone: 'UTC' })
const percent = new Intl.NumberFormat('en-GB', { style: 'percent', maximumFractionDigits: 1 })
const outcomes = computed(() => [
  { label: 'Home win', value: props.match.prob_home },
  { label: 'Draw', value: props.match.prob_draw },
  { label: 'Away win', value: props.match.prob_away },
])
const highest = computed(() => Math.max(...outcomes.value.map(outcome => outcome.value)))
</script>
<template>
  <tr role="row">
    <td role="cell" class="date"><time :datetime="match.match_date">{{ date.format(new Date(match.match_date)) }}</time></td>
    <td role="cell" class="club"><span class="mobile-label">Home team</span><TeamName :name="match.home_team" /></td>
    <td role="cell" class="club"><span class="mobile-label">Away team</span><TeamName :name="match.away_team" /></td>
    <td v-for="outcome in outcomes" :key="outcome.label" role="cell" class="outcome">
      <span class="mobile-label">{{ outcome.label }}</span>
      <span class="value" :class="{ highest: outcome.value === highest }">
        {{ percent.format(outcome.value) }}<span v-if="outcome.value === highest" class="sr-only">, highest probability</span>
      </span>
    </td>
  </tr>
</template>
