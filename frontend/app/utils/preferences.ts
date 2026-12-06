export const stations = [
  { id: 'sunset', name: 'Sunset 98.6', mood: 'Coastal synthwave' },
  { id: 'midnight', name: 'Midnight 88.4', mood: 'Noir after hours' },
  { id: 'neon', name: 'Neon Drive 105.2', mood: 'Arcade night drive' },
  { id: 'silent', name: 'Silent City', mood: 'Radio off' },
] as const
export const qualityLevels = {
  Low: { density: 0.35, pixelRatio: 0.75 },
  Medium: { density: 0.65, pixelRatio: 1 },
  High: { density: 0.85, pixelRatio: 1.5 },
  Ultra: { density: 1, pixelRatio: 2 },
}
export const defaults = {
  quality: 'Medium' as keyof typeof qualityLevels,
  particles: true, animate: true, camera: true, depth: true, reduced: false,
  mute: false, music: true, musicVolume: 0.45, effectsVolume: 0.55,
  station: 'sunset' as typeof stations[number]['id'],
}
export function readPreferences(input: unknown): typeof defaults {
  if (!input || typeof input !== 'object') return { ...defaults }
  const saved = input as Record<string, unknown>
  const volume = (value: unknown, fallback: number) =>
    typeof value === 'number' && Number.isFinite(value) ? Math.min(1, Math.max(0, value)) : fallback
  const flag = (key: keyof typeof defaults) => typeof saved[key] === 'boolean' ? saved[key] as boolean : Boolean(defaults[key])
  return {
    quality: typeof saved.quality === 'string' && Object.hasOwn(qualityLevels, saved.quality)
      ? saved.quality as keyof typeof qualityLevels : defaults.quality,
    particles: flag('particles'), animate: flag('animate'), camera: flag('camera'), depth: flag('depth'),
    reduced: flag('reduced'), mute: flag('mute'), music: flag('music'),
    musicVolume: volume(saved.musicVolume, defaults.musicVolume),
    effectsVolume: volume(saved.effectsVolume, defaults.effectsVolume),
    station: stations.find(station => station.id === saved.station)?.id ?? defaults.station,
  }
}
