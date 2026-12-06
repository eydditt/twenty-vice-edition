import { CircleHelp, Dog, Gamepad2, MapPin, Package, Smile, Sparkles, UserRound, Utensils } from 'lucide-vue-next'
import type { Mode } from '../types/api'

const categories = {
  animal: { icon: Dog, question: 'Does it live in water?' },
  'public figure': { icon: UserRound, question: 'Is this person known for sports?' },
  meme: { icon: Smile, question: 'Did it originate in a video?' },
  'fictional character': { icon: Sparkles, question: 'Does this character have powers?' },
  food: { icon: Utensils, question: 'Is it sweet?' },
  object: { icon: Package, question: 'Does it use electricity?' },
  place: { icon: MapPin, question: 'Is it in Asia?' },
  gaming: { icon: Gamepad2, question: 'Is it associated with a multiplayer game?' },
}

export function categoryInfo(category: string) {
  const name = category.trim().toLowerCase() as keyof typeof categories
  return Object.hasOwn(categories, name) ? categories[name] : { icon: CircleHelp, question: '' }
}
export function modeName(mode: Mode) { return mode === 'ai' ? 'AI Host' : 'Practice Mode' }
export function nearLatest({ scrollHeight, scrollTop, clientHeight }: Pick<HTMLElement, 'scrollHeight' | 'scrollTop' | 'clientHeight'>) {
  return scrollHeight - scrollTop - clientHeight <= 56
}
