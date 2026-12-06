<script setup lang="ts">
definePageMeta({ middleware: 'auth', key: route => route.path })
useSeoMeta({ title: 'The Unknown ? TWENTY' })
const route = useRoute()
</script>

<template><MissionHud :id="String(route.params.id)" /></template>
