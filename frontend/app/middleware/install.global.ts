
export default defineNuxtRouteMiddleware(async (to) => {
  if (import.meta.server) return
  const installed = useInstalled()
  if (!installed.checked.value) {
    await installed.refresh()
    if (installed.status.value) installed.capture()
  }
  if (installed.status.value && !installed.status.value.ready && to.path !== '/setup') {
    return navigateTo('/setup', { replace: true })
  }
})
