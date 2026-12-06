<script setup lang="ts">
import { ArrowLeft, ArrowRight, Building2, CheckCircle2, Coffee, Container, Crosshair, Landmark, Lock, MoonStar, RadioTower, Sailboat, Shield, Trees, Waves } from 'lucide-vue-next'
definePageMeta({ middleware: 'auth' })
useSeoMeta({ title: 'District Progress · TWENTY' })
const { campaign, load, pending, error } = useCampaign()
const landmarks = [Waves, Building2, Sailboat, Coffee, MoonStar, Container, Trees, Landmark, Shield, RadioTower]
onMounted(load)
</script>

<template>
  <section class="page-shell">
    <NuxtLink to="/menu" class="text-link"><ArrowLeft :size="17" /> Main menu</NuxtLink>
    <PageHeading eyebrow="DISTRICT PROGRESS" title="Vice City Campaign" subtitle="Ten districts. Ten mysteries. One legend." />
    <StatusPanel v-if="error || pending" :error="Boolean(error)" :loading="pending" :message="error || 'Loading campaign…'">
      <button v-if="error" class="text-link" @click="load">Retry</button>
    </StatusPanel>
    <template v-if="campaign">
      <div class="campaign-counter">
        <span>{{ campaign.completed_count }} of {{ campaign.total_levels }} districts completed</span>
        <progress :value="campaign.completed_count" :max="campaign.total_levels" aria-label="Districts completed" />
      </div>
      <ol class="district-list">
        <li v-for="district in campaign.districts" :key="district.id" class="glass district-card">
          <div class="district-mark"><component :is="landmarks[district.level - 1]" :size="22" aria-hidden="true" /><span class="sr-only">Level </span>{{ district.level }}</div>
          <div>
            <h2>{{ district.name }}</h2><p>{{ district.description }}</p>
            <span v-if="campaign.completed_levels.includes(district.level)" class="status-pill won"><CheckCircle2 :size="16" /> Completed</span>
            <span v-else-if="campaign.current_level === district.level" class="status-pill"><Crosshair :size="16" /> Current district</span>
            <span v-else class="status-pill locked"><Lock :size="15" /> Locked · Complete {{ campaign.districts[district.level - 2]?.name }}</span>
          </div>
          <NuxtLink v-if="campaign.current_level === district.level" class="btn btn-primary" to="/campaign">Continue <ArrowRight :size="18" /></NuxtLink>
        </li>
      </ol>
      <NuxtLink v-if="campaign.status === 'completed'" class="btn btn-primary" to="/campaign">View Finale <ArrowRight :size="18" /></NuxtLink>
    </template>
  </section>
</template>
