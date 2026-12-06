import type { Campaign, CampaignMission, Mode } from '~/types/api'
import { ApiError, friendlyError } from '~/utils/api-errors'

export function useCampaign() {
  const { request } = useApi()
  const campaign = ref<Campaign | null>(null)
  const pending = ref(false)
  const error = ref('')
  const failureStatus = ref<number | null>(null)

  async function run<T>(operation: () => Promise<T>): Promise<T | null> {
    if (pending.value) return null
    pending.value = true
    error.value = ''
    failureStatus.value = null
    try {
      return await operation()
    } catch (failure) {
      failureStatus.value = failure instanceof ApiError ? failure.status : null
      error.value = friendlyError(failure, { 409: 'Refresh your campaign before starting a mission.' })
      return null
    } finally {
      pending.value = false
    }
  }

  function load() {
    return run(async () => {
      campaign.value = await request<Campaign>('/campaign')
      return campaign.value
    })
  }

  function startMission(mode: Mode) {
    const current = campaign.value
    if (!current || current.status === 'completed') return Promise.resolve(null)
    return run(() => request<CampaignMission>('/campaign/mission', {
      method: 'POST',
      body: { campaign_id: current.id, expected_revision: current.revision, mode },
    }))
  }

  return { campaign: readonly(campaign), pending: readonly(pending), error: readonly(error), failureStatus: readonly(failureStatus), load, startMission }
}
