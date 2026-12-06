export type ViceTrack = 'sunset' | 'midnight' | 'neon'

type Note = [step: number, pitch: number, beats: number, level?: number]
type Rhythm = [step: number, level: number]
type Harmony = [bass: number, chord: number[]]

interface Arrangement {
  bpm: number
  swing: number
  harmony: Harmony[]
  bass: Note[][]
  melody: Note[][]
  kick: Rhythm[][]
  snare: Rhythm[][]
  hats: Rhythm[][]
}

const tracks: Record<ViceTrack, Arrangement> = {
  sunset: {
    bpm: 86,
    swing: 0.09,
    harmony: [
      [42, [54, 57, 61, 64, 68]], [38, [54, 57, 61, 62]],
      [45, [52, 57, 59, 61]], [40, [52, 56, 59, 61]],
    ],
    bass: [
      [[0, 0, 1.3], [7, 12, 0.5, 0.65], [10, 7, 0.75], [14, 12, 0.35, 0.55]],
      [[0, 0, 1.6], [9, 7, 0.65], [13, 12, 0.55, 0.65]],
    ],
    melody: [
      [[2, 73, 0.65], [5, 76, 0.55], [8, 78, 1.15], [14, 76, 0.4, 0.65]],
      [[0, 73, 0.85], [6, 69, 0.55], [10, 76, 0.95]],
      [[3, 71, 0.45], [6, 73, 0.55], [9, 76, 1.15], [15, 81, 0.35, 0.6]],
      [[2, 80, 0.6], [6, 76, 0.5], [12, 73, 0.65]],
      [[0, 78, 1.35], [7, 81, 0.65], [11, 80, 0.8]],
      [[2, 76, 0.6], [6, 73, 0.85], [12, 69, 0.85]],
      [[1, 71, 0.55], [5, 73, 0.55], [9, 76, 1.05]],
      [[1, 80, 0.5], [4, 76, 0.5], [8, 71, 0.9], [14, 68, 0.32, 0.6]],
    ],
    kick: [[[0, 1], [7, 0.6], [10, 0.8]], [[0, 1], [8, 0.8], [14, 0.55]]],
    snare: [[[4, 0.85], [12, 1]], [[4, 0.85], [11, 0.22], [12, 1]]],
    hats: [[[2, 0.7], [6, 0.5], [8, 0.3], [10, 0.8], [14, 0.6]], [[2, 0.7], [6, 0.6], [9, 0.4], [12, 0.4], [15, 0.45]]],
  },
  midnight: {
    bpm: 70,
    swing: 0.13,
    harmony: [
      [37, [49, 52, 56, 63]], [33, [48, 52, 56, 57]],
      [35, [47, 51, 54, 61]], [32, [47, 54, 56, 59]],
    ],
    bass: [
      [[0, 0, 2.2], [10, 0, 0.6, 0.55], [14, 12, 0.35, 0.5]],
      [[0, 0, 1.5], [8, 7, 0.7, 0.7], [12, 0, 0.65]],
    ],
    melody: [
      [[3, 68, 1.35], [10, 63, 0.8]],
      [[2, 64, 1.0], [12, 60, 0.65, 0.6]],
      [[1, 66, 1.3], [8, 63, 0.55], [14, 61, 0.5, 0.65]],
      [[4, 59, 1.6], [13, 66, 0.5, 0.65]],
      [[2, 73, 0.8], [8, 68, 1.2], [14, 64, 0.45, 0.6]],
      [[3, 64, 1.4], [12, 69, 0.65, 0.65]],
      [[4, 66, 1.35], [11, 63, 0.65]],
      [[0, 71, 0.85], [8, 66, 0.85], [14, 59, 0.43, 0.55]],
    ],
    kick: [[[0, 1], [10, 0.6]], [[0, 0.9], [8, 0.85], [15, 0.4]]],
    snare: [[[8, 0.75]], [[8, 0.7], [14, 0.35]]],
    hats: [[[2, 0.5], [7, 0.35], [12, 0.55]], [[2, 0.5], [6, 0.4], [11, 0.45], [15, 0.35]]],
  },
  neon: {
    bpm: 122,
    swing: 0.045,
    harmony: [
      [45, [57, 60, 64, 67]], [41, [53, 57, 60, 64]],
      [48, [55, 60, 64, 67]], [43, [55, 59, 62, 69]],
    ],
    bass: [
      [[0, 0, 0.42], [2, 12, 0.34, 0.72], [4, 0, 0.44], [7, 7, 0.24, 0.7], [8, 0, 0.44], [10, 12, 0.32, 0.72], [12, 0, 0.42], [14, 7, 0.32, 0.72]],
      [[0, 0, 0.48], [2, 7, 0.32, 0.7], [4, 0, 0.44], [6, 12, 0.34, 0.72], [8, 0, 0.44], [11, 7, 0.23, 0.67], [12, 0, 0.44], [14, 12, 0.33, 0.72]],
    ],
    melody: [
      [[1, 76, 0.27], [3, 79, 0.28], [6, 81, 0.52], [10, 84, 0.42], [14, 79, 0.29]],
      [[1, 76, 0.33], [4, 72, 0.42], [8, 77, 0.45], [12, 81, 0.55]],
      [[1, 79, 0.3], [3, 76, 0.3], [6, 84, 0.68], [12, 83, 0.4], [14, 79, 0.31]],
      [[2, 74, 0.32], [5, 79, 0.46], [9, 83, 0.5], [13, 81, 0.45]],
      [[1, 88, 0.3], [3, 84, 0.3], [6, 81, 0.56], [11, 79, 0.42], [14, 76, 0.31]],
      [[2, 77, 0.32], [5, 81, 0.7], [10, 84, 0.45], [14, 81, 0.42]],
      [[1, 79, 0.33], [5, 76, 0.35], [7, 79, 0.32], [10, 84, 0.38], [13, 86, 0.5]],
      [[2, 83, 0.44], [6, 79, 0.45], [10, 74, 0.45], [13, 71, 0.46]],
    ],
    kick: [[[0, 1], [4, 0.8], [8, 0.95], [12, 0.8]], [[0, 1], [4, 0.85], [8, 0.95], [12, 0.8], [15, 0.45]]],
    snare: [[[4, 0.8], [12, 1]], [[4, 0.85], [10, 0.3], [12, 1], [15, 0.25]]],
    hats: [[[2, 0.8], [6, 0.78], [10, 0.8], [14, 0.78]], [[2, 0.8], [6, 0.66], [7, 0.33], [10, 0.78], [14, 0.8], [15, 0.4]]],
  },
}

const pitch = (midi: number) => 440 * 2 ** ((midi - 69) / 12)

interface Voice {
  source: AudioScheduledSourceNode
  nodes: AudioNode[]
  end: number
}

interface Tone {
  wave: OscillatorType
  level: number
  attack: number
  release: number
  cutoff?: number
  bend?: number
  detune?: number
}

const timbres = {
  sunset: {
    pad: { wave: 'triangle', level: 0.026, attack: 0.26, release: 0.64, cutoff: 1050 },
    bass: { wave: 'triangle', level: 0.13, attack: 0.024, release: 0.19, cutoff: 450 },
    lead: { wave: 'triangle', level: 0.07, attack: 0.021, release: 0.31, cutoff: 1600 },
  },
  midnight: {
    pad: { wave: 'sawtooth', level: 0.024, attack: 0.65, release: 0.95, cutoff: 430 },
    bass: { wave: 'sine', level: 0.20, attack: 0.045, release: 0.25 },
    lead: { wave: 'sine', level: 0.077, attack: 0.07, release: 0.5 },
  },
  neon: {
    pad: { wave: 'sawtooth', level: 0.021, attack: 0.09, release: 0.4, cutoff: 950 },
    bass: { wave: 'sawtooth', level: 0.13, attack: 0.012, release: 0.087, cutoff: 460 },
    lead: { wave: 'square', level: 0.053, attack: 0.012, release: 0.17, cutoff: 1820 },
  },
} satisfies Record<ViceTrack, { pad: Tone; bass: Tone; lead: Tone }>

function makeNoise(context: AudioContext) {
  const buffer = context.createBuffer(1, Math.ceil(context.sampleRate / 4), context.sampleRate)
  const samples = buffer.getChannelData(0)
  let seed = 4513
  for (let i = 0; i < samples.length; i++) {
    seed = (Math.imul(1664525, seed) + 1013904223) >>> 0
    samples[i] = seed / 2147483648 - 1
  }
  return buffer
}

export function startViceTrack(context: AudioContext, output: AudioNode, station: ViceTrack): () => void {
  const song = tracks[station]
  const instrument = timbres[station]
  const beat = 60 / song.bpm
  const sixteenth = beat / 4
  const noise = makeNoise(context)
  const bus = context.createGain()
  const lead = context.createGain()
  const echo = context.createDelay(1)
  const echoLevel = context.createGain()
  const compressor = context.createDynamicsCompressor()
  const start = context.currentTime + 0.055
  const level = station === 'neon' ? 0.79 : 0.91
  bus.gain.setValueAtTime(0, context.currentTime)
  bus.gain.linearRampToValueAtTime(level, start + 0.31)
  compressor.threshold.value = -13
  compressor.ratio.value = 3
  lead.connect(bus)
  echo.delayTime.value = beat * 0.75
  echoLevel.gain.value = station === 'midnight' ? 0.35 : 0.2
  lead.connect(echo).connect(echoLevel).connect(bus)
  bus.connect(compressor).connect(output)

  const voices = new Set<Voice>()
  let position = 0
  let stopped = false
  let fadeTimer: ReturnType<typeof setTimeout> | undefined

  function play(source: AudioScheduledSourceNode, nodes: AudioNode[], time: number, end: number) {
    const voice = { source, nodes, end }
    voices.add(voice)
    const release = () => {
      voices.delete(voice)
      source.disconnect()
      for (const node of nodes) node.disconnect()
    }
    source.onended = release
    source.start(time)
    source.stop(end)
  }

  function tone(time: number, midi: number, length: number, gain: number, sound: Tone, outputNode = bus) {
    const oscillator = context.createOscillator()
    const envelope = context.createGain()
    const sustain = time + Math.max(length, sound.attack)
    const end = sustain + sound.release + 0.025
    oscillator.type = sound.wave
    oscillator.detune.value = sound.detune ?? 0
    oscillator.frequency.setValueAtTime(pitch(midi), time)
    if (sound.bend) oscillator.frequency.exponentialRampToValueAtTime(sound.bend, time + 0.12)
    envelope.gain.setValueAtTime(0.0001, time)
    envelope.gain.exponentialRampToValueAtTime(Math.max(0.0002, gain * sound.level), time + sound.attack)
    envelope.gain.exponentialRampToValueAtTime(Math.max(0.00015, gain * sound.level * 0.59), sustain + 0.005)
    envelope.gain.exponentialRampToValueAtTime(0.0001, end - 0.007)
    const nodes: AudioNode[] = [envelope]
    oscillator.connect(envelope)
    if (sound.cutoff) {
      const filter = context.createBiquadFilter()
      filter.frequency.value = sound.cutoff
      filter.Q.value = 0.62
      envelope.connect(filter).connect(outputNode)
      nodes.push(filter)
    } else {
      envelope.connect(outputNode)
    }
    play(oscillator, nodes, time, end)
  }

  function percussion(time: number, accent: number, type: 'hat' | 'snare') {
    const source = context.createBufferSource()
    const filter = context.createBiquadFilter()
    const envelope = context.createGain()
    const short = type === 'hat'
    const duration = short ? 0.062 : 0.16
    source.buffer = noise
    filter.type = short ? 'highpass' : 'bandpass'
    filter.frequency.value = short ? 6300 : 1650
    filter.Q.value = short ? 0.38 : 0.66
    envelope.gain.setValueAtTime(0.0001, time)
    envelope.gain.exponentialRampToValueAtTime((short ? 0.096 : 0.15) * accent, time + 0.009)
    envelope.gain.exponentialRampToValueAtTime(0.0001, time + duration)
    source.connect(filter).connect(envelope).connect(bus)
    play(source, [filter, envelope], time, time + duration + 0.01)
  }

  function arrange(time: number, index: number) {
    const bar = Math.floor(index / 16)
    const step = index % 16
    const pattern = bar % 2
    const [root, chord] = song.harmony[bar % song.harmony.length]!
    if (step === 0) {
      chord.forEach((note, voice) => {
        const offset = voice * 0.032
        const detune = voice % 2 ? -3 : 3
        tone(time + offset, note, beat * 3.55, 1 - voice * 0.09, { ...instrument.pad, detune })
      })
      if (station !== 'neon') {
        tone(time, chord[0]! + 12, beat * 2.6, 0.38, { ...instrument.pad, detune: -9, wave: 'sine' })
      }
    }
    for (const [at, shift, duration, accent = 1] of song.bass[pattern]!) {
      if (step === at) tone(time, root + shift, duration * beat, accent, instrument.bass)
    }
    for (const [at, note, duration, accent = 1] of song.melody[bar % song.melody.length]!) {
      if (step === at) tone(time, note, duration * beat, accent, instrument.lead, lead)
    }
    for (const [at, accent] of song.kick[pattern]!) {
      if (step === at) tone(time, 41, 0.015, accent, { wave: 'sine', level: 0.26, attack: 0.008, release: 0.17, bend: 43 })
    }
    for (const [at, accent] of song.snare[pattern]!) {
      if (step === at) percussion(time, accent, 'snare')
    }
    for (const [at, accent] of song.hats[pattern]!) {
      if (step === at) percussion(time, accent, 'hat')
    }
  }

  function schedule() {
    if (stopped || context.state !== 'running') return
    const now = context.currentTime
    position = Math.max(position, Math.ceil((now - start) / sixteenth))
    while (start + position * sixteenth < now + 0.2) {
      const swing = position % 2 ? song.swing * sixteenth : 0
      arrange(start + position * sixteenth + swing, position)
      position++
    }
  }

  function dispose() {
    if (fadeTimer !== undefined) clearTimeout(fadeTimer)
    for (const voice of voices) {
      voice.source.onended = null
      if (context.state !== 'closed' && voice.end > context.currentTime) voice.source.stop()
      voice.source.disconnect()
      for (const node of voice.nodes) node.disconnect()
    }
    voices.clear()
    lead.disconnect()
    echo.disconnect()
    echoLevel.disconnect()
    bus.disconnect()
    compressor.disconnect()
  }

  schedule()
  const timer = setInterval(schedule, 42)

  return () => {
    if (stopped) return
    stopped = true
    clearInterval(timer)
    if (context.state !== 'running') {
      dispose()
      return
    }
    const now = context.currentTime
    const fade = 0.26
    if (typeof bus.gain.cancelAndHoldAtTime === 'function') {
      bus.gain.cancelAndHoldAtTime(now)
    } else {
      bus.gain.cancelScheduledValues(now)
      bus.gain.setValueAtTime(bus.gain.value, now)
    }
    bus.gain.linearRampToValueAtTime(0, now + fade)
    fadeTimer = setTimeout(dispose, (fade + 0.06) * 1000)
  }
}
