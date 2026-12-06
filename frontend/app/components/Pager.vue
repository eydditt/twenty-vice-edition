<script setup lang="ts">
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
defineProps<{ offset: number; limit: number; more: boolean; busy?: boolean }>()
defineEmits<{ change: [offset: number] }>()
</script>

<template>
  <nav aria-label="Pagination" class="pager">
    <button type="button" class="btn btn-quiet" :disabled="offset === 0 || busy" @click="$emit('change', Math.max(0, offset - limit))">
      <ChevronLeft :size="17" aria-hidden="true" /> Previous
    </button>
    <span>Page {{ Math.floor(offset / limit) + 1 }}</span>
    <button type="button" class="btn btn-quiet" :disabled="!more || busy" @click="$emit('change', offset + limit)">
      Next <ChevronRight :size="17" aria-hidden="true" />
    </button>
  </nav>
</template>
