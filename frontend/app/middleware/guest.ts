export default defineNuxtRouteMiddleware(async () => {
  try {
    if (await useSession().ensure()) return navigateTo('/menu')
  } catch {
    return
  }
})
