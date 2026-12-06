export default defineNuxtRouteMiddleware(async (to) => {
  try {
    if (await useSession().ensure()) return
    return navigateTo({ path: '/login', query: { next: to.path } })
  } catch {
    return abortNavigation(createError({ statusCode: 503, statusMessage: 'Game service unavailable.' }))
  }
})
