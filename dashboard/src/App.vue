<script setup lang="ts">
import DashboardHeader from './components/DashboardHeader.vue'
import UpcomingMatches from './components/UpcomingMatches.vue'
import SectionPlaceholder from './components/SectionPlaceholder.vue'
import { mockPredictions } from './data/mockPredictions'
</script>
<template>
  <DashboardHeader />
  <main>
    <UpcomingMatches :matches="mockPredictions" />
    <div class="future-sections">
      <SectionPlaceholder title="Team Form" icon="shirt" />
      <SectionPlaceholder title="Season Statistics" icon="bars" />
      <SectionPlaceholder title="Model Performance" icon="target" />
    </div>
  </main>
</template>
