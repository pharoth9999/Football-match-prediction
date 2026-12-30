<script setup lang="ts">
import MatchPrediction from './MatchPrediction.vue'
import type { Prediction } from '@/types/prediction'

defineProps<{ matches: Prediction[] }>()
const columns = ['Date', 'Home team', 'Away team', 'Home win', 'Draw', 'Away win']
</script>

<template>
  <section class="sheet" aria-labelledby="upcoming">
    <div class="sheet-heading">
      <h2 id="upcoming">Upcoming Matches</h2>
      <p id="probability-key" class="legend">Highest predicted probability</p>
    </div>
    <table role="table" aria-labelledby="upcoming" aria-describedby="probability-key">
      <thead role="rowgroup">
        <tr role="row">
          <th v-for="column in columns" :key="column" scope="col" role="columnheader">
            {{ column }}
          </th>
        </tr>
      </thead>
      <tbody role="rowgroup">
        <MatchPrediction v-for="match in matches" :key="match.fixture_id" :match="match" />
      </tbody>
    </table>
  </section>
</template>
