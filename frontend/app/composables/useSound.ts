import type { defaults } from '~/utils/preferences'

type Station = typeof defaults.station
type DistrictAmbience = 'ocean' | 'city' | 'industrial' | 'wetland' | 'wind'
type Cue = 'intro' | 'hover' | 'select' | 'start' | 'connect' | 'ask' | 'guess' | 'thinking' | 'move'
  | 'yes' | 'no' | 'sometimes' | 'unclear' | 'hintReady' | 'hint' | 'warning' | 'win' | 'loss' | 'footstep' | 'arrival' | 'finale'
const cues: Record<Cue, number[]> = {
  intro: [196, 294, 392, 494],
  hover: [523], select: [349, 523], start: [196, 293, 392], connect: [440, 490, 660],
  ask: [320, 410], guess: [523, 698], thinking: [220, 247], move: [392, 523],
  yes: [440, 659], no: [415, 277], sometimes: [349, 440, 392], unclear: [392, 330, 349],
  hintReady: [440, 554, 740], hint: [330, 494, 659],
  warning: [174, 174], win: [392, 523, 659, 784, 1047], loss: [330, 247, 165],
  footstep: [83], arrival: [262, 392, 523], finale: [262, 330, 392, 523, 659, 784, 1047],
}
let bus: { context: AudioContext; music: GainNode; effects: GainNode; analyser: AnalyserNode } | undefined
let stopTrack: (() => void) | undefined
let rendered: Station = 'silent'
let generation = 0
let lastCue = -Infinity

export function useSound() {
  const { settings } = usePreferences()
  const enabled = useState('vice:audio-active', () => false)
  const playing = useState('vice:radio-playing', () => false)
  const tension = useState('vice:audio-tension', () => 0)
  const visible = useState('vice:audio-visible', () => true)

  async function sync() {
    if (!bus) return
    const { context, effects, music } = bus
    const value = settings.value
    const audible = enabled.value && !value.mute && visible.value && context.state === 'running'
    const station = audible && value.music ? value.station : 'silent'
    effects.gain.setTargetAtTime(audible ? value.effectsVolume : 0, context.currentTime, 0.04)
    music.gain.setTargetAtTime(audible ? value.musicVolume * (1 + tension.value * 0.12) : 0, context.currentTime, 0.18)
    if (rendered === station) return
    const current = ++generation
    stopTrack?.()
    stopTrack = undefined
    playing.value = false
    rendered = station
    if (station === 'silent') return
    try {
      const { startViceTrack } = await import('~/utils/viceTracks')
      if (current !== generation || bus?.context !== context) return
      stopTrack = startViceTrack(context, music, station)
      playing.value = true
    } catch {
      if (current === generation) rendered = 'silent'
    }
  }

  async function unlock() {
    if (!import.meta.client || !window.AudioContext) return
    try {
      if (!bus) {
        const context = new AudioContext()
        const music = context.createGain()
        const effects = context.createGain()
        const analyser = context.createAnalyser()
        analyser.fftSize = 32
        music.gain.value = effects.gain.value = 0
        music.connect(analyser).connect(context.destination)
        effects.connect(context.destination)
        bus = { context, music, effects, analyser }
      }
      await bus.context.resume()
      enabled.value = true
      await sync()
    } catch { enabled.value = false }
  }

  function toggle() {
    if (!enabled.value) { settings.value.mute = false; void unlock().then(() => play('connect')) }
    else settings.value.mute = !settings.value.mute
  }

  function play(kind: Cue) {
    if (!enabled.value || settings.value.mute || !visible.value || !bus || bus.context.state !== 'running') return
    const { context, effects } = bus
    const priority = kind === 'win' || kind === 'loss' || kind === 'warning' || kind === 'hintReady' || kind === 'finale'
    const cooldown = kind === 'hover' ? 0.28 : 0.14
    if (!priority && context.currentTime - lastCue < cooldown) return
    lastCue = context.currentTime
    cues[kind].forEach((frequency, index) => {
      const oscillator = context.createOscillator()
      const gain = context.createGain()
      const start = context.currentTime + index * (kind === 'win' || kind === 'finale' ? 0.125 : 0.08)
      oscillator.type = kind === 'loss' || kind === 'warning' ? 'sine' : 'triangle'
      oscillator.frequency.value = frequency
      gain.gain.setValueAtTime(0.0001, start)
      gain.gain.exponentialRampToValueAtTime(kind === 'footstep' ? .038 : kind === 'hover' ? .045 : .13, start + .02)
      gain.gain.exponentialRampToValueAtTime(0.0001, start + (kind === 'footstep' ? .105 : .24))
      oscillator.connect(gain).connect(effects)
      oscillator.onended = () => { oscillator.disconnect(); gain.disconnect() }
      oscillator.start(start)
      oscillator.stop(start + 0.25)
    })
  }

  function spectrum(data: Uint8Array<ArrayBuffer>) { bus?.analyser.getByteFrequencyData(data) }

  function ambience(theme: DistrictAmbience) {
    if (!enabled.value || !bus || bus.context.state !== 'running') return
    const { context, effects } = bus
    const seconds = 3
    const buffer = context.createBuffer(1, context.sampleRate * seconds, context.sampleRate)
    const data = buffer.getChannelData(0)
    let seed = 392507
    let previous = 0
    for (let i = 0; i < data.length; i++) {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
      previous = previous * .87 + (seed / 0xffffffff - .5) * .13
      const phase = i / data.length
      const wash = theme === 'ocean' || theme === 'wind' ? .54 + .42 * Math.sin(phase * Math.PI * 2) ** 2 : .67
      data[i] = previous * wash * Math.min(1, phase * 25, (1 - phase) * 25)
    }
    const source = context.createBufferSource()
    source.buffer = buffer
    source.loop = true
    const filter = context.createBiquadFilter()
    filter.type = 'lowpass'
    filter.frequency.value = { ocean: 370, city: 510, industrial: 185, wetland: 940, wind: 250 }[theme]
    const level = context.createGain()
    level.gain.setValueAtTime(0, context.currentTime)
    level.gain.linearRampToValueAtTime(.14, context.currentTime + .3)
    source.connect(filter).connect(level).connect(effects)
    source.onended = () => { source.disconnect(); filter.disconnect(); level.disconnect() }
    source.start()
    return () => {
      if (context.state === 'closed') return
      level.gain.setTargetAtTime(0, context.currentTime, .045)
      source.stop(context.currentTime + .2)
    }
  }
  function mount() {
    const onVisibility = () => { visible.value = !document.hidden; void sync() }
    document.addEventListener('visibilitychange', onVisibility)
    const stop = watch([settings, tension], () => { void sync() }, { deep: true })
    return () => {
      stop()
      document.removeEventListener('visibilitychange', onVisibility)
      ++generation
      stopTrack?.()
      stopTrack = undefined
      rendered = 'silent'
      lastCue = -Infinity
      playing.value = false
      if (bus) void bus.context.close().catch(() => {})
      bus = undefined
    }
  }
  return { enabled, playing, tension, unlock, toggle, play, mount, spectrum, ambience }
}
