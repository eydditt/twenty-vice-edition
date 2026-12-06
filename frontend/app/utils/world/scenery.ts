import * as THREE from 'three'
import type { WorldLevel } from './types'

type Shape = 'box' | 'round' | 'cone' | 'ball' | 'frond'
type Point = [number, number, number]
type Piece = { matrix: THREE.Matrix4; color: THREE.Color }
type Finish = 'solid' | 'light' | 'distant'

const pale = '#e5d8b8'
const ink = '#252335'
const glass = '#344054'

function frondGeometry() {
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute('position', new THREE.Float32BufferAttribute([
    0, 0, 0, .06, .055, .38, 0, .15, .68,
    0, 0, 0, 0, .15, .68, -.10, .03, .48,
    .06, .055, .38, .10, .025, .72, 0, .15, .68,
    -.10, .03, .48, 0, .15, .68, -.075, .01, .83,
    0, .15, .68, .10, .025, .72, 0, -.06, 1,
    -.075, .01, .83, 0, .15, .68, 0, -.06, 1,
  ], 3))
  geometry.computeVertexNormals()
  return geometry
}

export function buildScenery(scene: THREE.Scene, level: WorldLevel, density: number) {
  const root = new THREE.Group()
  root.name = level.id + '-scenery'
  scene.add(root)
  const geometries = {
    box: new THREE.BoxGeometry(),
    round: new THREE.CylinderGeometry(.5, .54, 1, 8),
    cone: new THREE.ConeGeometry(.5, 1, 8),
    ball: new THREE.IcosahedronGeometry(.5, 1),
    frond: frondGeometry(),
  }
  const finishes = {
    solid: new THREE.MeshStandardMaterial({ roughness: .86, side: THREE.DoubleSide }),
    light: new THREE.MeshBasicMaterial(),
    distant: new THREE.MeshLambertMaterial(),
  }
  const bins = new Map<string, { shape: Shape; finish: Finish; pieces: Piece[] }>()
  const batches: THREE.InstancedMesh[] = []
  const extraGeometries: THREE.BufferGeometry[] = []
  const extraMaterials: THREE.Material[] = []
  const textures: THREE.Texture[] = []
  const signCache = new Map<string, THREE.CanvasTexture>()
  const transform = new THREE.Object3D()
  const colors = new Map<string, THREE.Color>()
  const litWindows = ['#efc486', '#83d8e2', '#ff88c6', '#a4c9f2', '#e8a862', '#93c5cc']
  const theme = level.theme
  const floor = level.base
  const dim = density < .78
  let clock = 0

  function color(value: string) {
    let cached = colors.get(value)
    if (!cached) {
      cached = new THREE.Color(value)
      colors.set(value, cached)
    }
    return cached
  }

  function part(shape: Shape, point: Point, size: Point, tint: string, finish: Finish = 'solid', rotation: Point = [0, 0, 0]) {
    const key = shape + ':' + finish
    let bin = bins.get(key)
    if (!bin) {
      bin = { shape, finish, pieces: [] }
      bins.set(key, bin)
    }
    transform.position.set(...point)
    transform.scale.set(...size)
    transform.rotation.set(...rotation)
    transform.updateMatrix()
    bin.pieces.push({ matrix: transform.matrix.clone(), color: color(tint) })
  }

  function box(x: number, y: number, z: number, w: number, h: number, d: number, tint: string, finish: Finish = 'solid', ry = 0) {
    part('box', [x, y, z], [w, h, d], tint, finish, [0, ry, 0])
  }

  function sign(text: string, x: number, y: number, z: number, width: number, tint: string) {
    box(x, y, z - .075, width + .22, .73, .19, '#1b1430')
    box(x, y - .39, z - .025, width + .2, .045, .1, tint, 'light')
    let texture = signCache.get(text + tint)
    if (!texture) {
      const canvas = document.createElement('canvas')
      canvas.width = 512
      canvas.height = 118
      const context = canvas.getContext('2d')
      if (!context) return
      context.fillStyle = '#1a132e'
      context.fillRect(0, 0, 512, 118)
      context.strokeStyle = tint
      context.lineWidth = 3
      context.strokeRect(8, 8, 496, 102)
      context.font = '800 54px "Arial Narrow", Arial, sans-serif'
      context.textBaseline = 'middle'
      context.textAlign = 'center'
      context.fillStyle = '#fff0d1'
      context.shadowColor = tint
      context.shadowBlur = 12
      context.fillText(text.toUpperCase().slice(0, 32), 256, 61, 455)
      texture = new THREE.CanvasTexture(canvas)
      texture.colorSpace = THREE.SRGBColorSpace
      signCache.set(text + tint, texture)
      textures.push(texture)
    }
    const geometry = new THREE.PlaneGeometry(width, .69)
    const material = new THREE.MeshBasicMaterial({ map: texture })
    extraGeometries.push(geometry)
    extraMaterials.push(material)
    const label = new THREE.Mesh(geometry, material)
    label.position.set(x, y, z + .026)
    root.add(label)
  }

  const themeFooting = theme === 'facility' ? '#393448' : theme === 'rooftop' ? '#3d353f' : floor
  if (!level.water || theme === 'coast' || theme === 'docks' || theme === 'neighborhood') {
    box(0, -.22, 0, level.size.w + 2, .42, level.size.d + 2, themeFooting)
  }
  if (level.water) {
    const shoreline = theme === 'coast' || theme === 'docks' || theme === 'neighborhood'
    const waterGeometry = new THREE.PlaneGeometry(
      shoreline ? 210 : Math.max(180, level.size.w * 3), Math.max(170, level.size.d * 2),
    )
    const waterMaterial = new THREE.ShaderMaterial({
      uniforms: { tint: { value: color(level.water) }, glow: { value: color(level.light) }, time: { value: 0 } },
      vertexShader: `
        varying vec2 waterPoint;
        void main(){
          waterPoint = (modelMatrix * vec4(position,1.0)).xz;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(position,1.0);
        }
      `,
      fragmentShader: `
        varying vec2 waterPoint;
        uniform vec3 tint;
        uniform vec3 glow;
        uniform float time;
        void main(){
          float wave = sin(waterPoint.y*2.1 + sin(waterPoint.x*.41 + time*.43)*.8 - time*.9);
          wave += sin(waterPoint.y*4.4 + waterPoint.x*.25 + time*1.18)*.42;
          float trail = exp(-abs(waterPoint.x - 21. + sin(waterPoint.y*.12 + time*.52)*2.)*.07);
          float edge = smoothstep(.77, 1.2, wave);
          vec3 tone = tint * (.66 + wave*.10) + glow*(edge * (.019 + .24*trail));
          gl_FragColor = vec4(tone, 1.0);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
        }
      `,
    })
    extraGeometries.push(waterGeometry)
    extraMaterials.push(waterMaterial)
    const plane = new THREE.Mesh(waterGeometry, waterMaterial)
    plane.rotation.x = -Math.PI / 2
    plane.position.set(shoreline ? level.size.w * .6 : 0, -.46, -12)
    root.add(plane)
    if (!shoreline) {
      for (const segment of level.walkable) {
        box(segment.x, -.15, segment.z, segment.w, .29, segment.d, theme === 'wetland' ? '#695036' : floor)
      }
    }
    const waterTime = waterMaterial.uniforms.time!
    waterTime.value = 0
  }
  if (theme === 'rooftop') {
    box(0, -5.2, 0, level.size.w + .42, 10, level.size.d + .42, '#282541')
    for (const north of [-1, 1]) {
      box(0, .19, north * level.size.d / 2, level.size.w + .46, .38, .30, '#afa598')
      box(north * level.size.w / 2, .19, 0, .30, .38, level.size.d + .46, '#afa598')
      box(0, .41, north * level.size.d / 2, level.size.w + .46, .055, .32, '#e9b679', 'light')
      box(north * level.size.w / 2, .41, 0, .32, .055, level.size.d + .46, '#e9b679', 'light')
    }
  }

  for (const [order, patch] of level.ground.entries()) {
    const { x, z, w, d, kind } = patch
    const tint = patch.color ?? { road:'#55475b', walk:'#a4827e', wood:'#956c4b', garden:'#477058', roof:'#71677b', helipad:'#514c60' }[kind]
    const rise = order * .009
    box(x, -.015 + rise, z, w, .055, d, tint)
    switch (kind) {
      case 'wood': {
        const alongZ = d >= w
        const width = alongZ ? w : d
        const length = alongZ ? d : w
        for (let step = -.5 * length + .26, i = 0; step < .5 * length - .12; step += dim ? .65 : .38, i++) {
          const stride = dim ? .65 : .38
          const plank = i % 3 === 1 ? '#aa8061' : tint
          box(x + (alongZ ? 0 : step), .027 + rise, z + (alongZ ? step : 0),
            alongZ ? width - .05 : stride - .038, .025, alongZ ? stride - .038 : width - .05, plank)
        }
        for (const side of [-1, 1]) {
          box(x + (alongZ ? side * (width / 2 - .08) : 0), .057 + rise, z + (alongZ ? 0 : side * (width / 2 - .08)),
            alongZ ? .11 : length, .11, alongZ ? length : .11, '#dcac78')
        }
        break
      }
      case 'road': {
        const alongZ = d > w
        const width = alongZ ? w : d
        const length = alongZ ? d : w
        if (width >= 3.2) {
          for (let p = -length / 2 + 1.8; p < length / 2 - 1.2; p += 4) {
            box(x + (alongZ ? 0 : p), .016 + rise, z + (alongZ ? p : 0),
              alongZ ? .095 : 1.55, .01, alongZ ? 1.55 : .095, '#f2c193')
          }
        }
        for (const side of [-1, 1]) {
          box(x + (alongZ ? side * (width / 2 - .07) : 0), .015 + rise, z + (alongZ ? 0 : side * (width / 2 - .07)),
            alongZ ? .065 : length, .011, alongZ ? length : .065, '#b38d8b')
        }
        break
      }
      case 'helipad': {
        const ring = .78 * Math.min(w, d)
        const mark = new THREE.RingGeometry(ring * .40, ring * .44, 40)
        const paint = new THREE.MeshBasicMaterial({ color: '#d4b799', side: THREE.DoubleSide })
        const helipad = new THREE.Mesh(mark, paint)
        helipad.rotation.x = -Math.PI * .5
        helipad.position.set(x, .02 + rise, z)
        root.add(helipad)
        extraGeometries.push(mark)
        extraMaterials.push(paint)
        for (const side of [-1, 1]) box(x + side * ring * .17, .021 + rise, z, .18, .016, ring * .46, pale)
        box(x, .02 + rise, z, ring * .34, .017, .17, pale)
        break
      }
      case 'garden':
        break
      default: {
        if (w < 2.6 && d < 2.6) break
        const lineTint = theme === 'facility' ? level.accent : '#dcc1ab'
        for (const side of [-1, 1]) {
          box(x + side * (w / 2 - .08), .014, z, .075, .008, d, lineTint, theme === 'facility' ? 'light' : 'solid')
        }
      }
    }
  }

  for (const building of level.blocks) {
    const { x, z, w, d, h, kind, color: tint } = building
    const front = z + d / 2
    if (kind === 'rock') {
      part('ball', [x, h * .3, z], [w * .99, h * 1.4, d * .99], tint)
      part('ball', [x + w * .09, h * .41, z - d * .13], [w * .70, h, d * .70], '#676477')
      continue
    }
    if (kind === 'fountain') {
      part('round', [x, h * .37, z], [w, h * .75, d], tint)
      part('round', [x, h * .75, z], [w * .89, .055, d * .89], '#59bfd0', 'light')
      part('round', [x, h * .95, z], [.3, h * .5, .3], pale)
      part('ball', [x, h * 1.22, z], [.48, .23, .48], '#aad5d7')
      continue
    }
    if (kind === 'hedge') {
      box(x, h / 2, z, w, h, d, tint)
      const n = Math.max(2, Math.round(w / .95))
      for (let i = 0; i < n; i++) {
        part('ball', [x - w / 2 + (i + .5) * w / n, h - .04, z], [w / n * .99, .45, d], i % 2 ? '#507659' : '#395f48')
      }
      continue
    }
    if (kind === 'container') {
      box(x, h / 2, z, w, h, d, tint)
      box(x, .09, z, w * .99, .12, d * .99, ink)
      box(x, h - .09, z, w * .99, .12, d * .99, ink)
      const ribs = Math.floor(d / .66)
      for (let rib = 1; rib < ribs; rib++) {
        for (const side of [-1, 1]) box(x + w / 2 * side, h / 2, z - d / 2 + rib * d / ribs, .061, h * .86, .08, '#ab8d81')
      }
      for (const side of [-1, 1]) box(x + side * w * .25, h * .51, front + .02, .037, h * .74, .037, '#ccbcab')
      if (building.sign) sign(building.sign, x, h * .71, front, Math.min(w * .73, 4), level.accent)
      continue
    }
    box(x, h / 2, z, w, h, d, tint)
    if (kind === 'wall') {
      box(x, .14, z, w, .24, d, '#7a8997')
      box(x, h - .12, z, w, .16, d, '#202839')
      if (w > 2) {
        box(x, Math.min(1.7, h * .5), front, w, .07, .035, level.accent, 'light')
        for (let marker = 1; marker < w; marker += 2.4) {
          box(x - w / 2 + marker, h * .53, front + .018, .11, h * .72, .06, '#3e5360')
        }
      }
      if (building.sign) sign(building.sign, x, Math.min(h * .72, 2.65), front, Math.min(w * .84, 5.3), level.accent)
      continue
    }

    const tall = kind === 'tower'
    const decorative = kind === 'deco' || kind === 'cafe' || kind === 'villa' || kind === 'club'
    const trim = decorative ? pale : '#aaa3a7'
    const stories = Math.min(11, Math.max(1, Math.floor(h / (tall ? 2.42 : 2.32))))
    const step = h / stories
    if (kind === 'warehouse') {
      box(x, h + .035, z, w * 1.04, .19, d * 1.04, '#292f45')
      const entries = Math.min(4, Math.max(1, Math.floor(w / 3.0)))
      for (let i = 0; i < entries; i++) {
        const px = x - w / 2 + (i + .5) * w / entries
        box(px, h * .35, front + .015, w / entries * .73, h * .7, .061, '#334052')
        for (let strip = .25; strip < h * .66; strip += .32) box(px, strip, front + .054, w / entries * .67, .038, .02, '#646571')
        box(px, h * .75, front + .035, .38, .10, .085, '#ffd487', 'light')
      }
    } else {
      const horizontal = decorative ? .105 : .065
      box(x, h - horizontal, z, w * 1.01, horizontal * 1.9, d * 1.01, trim)
      for (let story = 0; story < stories; story++) {
        const y = (story + .53) * step
        const columns = Math.max(1, Math.min(8, Math.floor(w / (dim && tall ? 1.82 : 1.19))))
        const across = w / (columns + .5)
        for (let i = 0; i < columns; i++) {
          const wx = x + across * (i - (columns - 1) / 2)
          const windowColor = litWindows[(i * 3 + story + Math.floor(w * 11)) % litWindows.length]!
          const bright = story === 0 || (i + story * 3) % 5 < 3
          box(wx, y, front + .023, across * .70, step * .52, .046, trim)
          box(wx, y, front + .050, across * .59, step * .43, .04, bright ? windowColor : glass, bright ? 'light' : 'solid')
          if (!dim && (decorative || story === 0)) box(wx, y, front + .074, .033, step * .43, .019, trim)
        }
        if (!dim && story > 0 && d > 2) {
          for (const side of [-1, 1]) {
            for (let p = -d / 2 + .67; p < d / 2 - .25; p += tall ? 1.30 : 1.12) {
              box(x + side * (w / 2 + .017), y, z + p, .039, step * .34, .47, story % 2 ? '#57a7b9' : glass, story % 2 ? 'light' : 'solid')
            }
          }
        }
        if (decorative) box(x, (story + .93) * step, z, w * 1.013, .073, d * 1.012, story % 2 ? trim : '#eee0d0')
      }
      if (kind === 'deco') {
        box(x, h + .26, z - d * .08, w * .62, .63, d * .69, tint)
        box(x, h + .6, z - d * .08, w * .4, .25, d * .54, trim)
        for (const side of [-1, 1]) box(x + side * w * .35, h * .50, front + .065, .079, h * .84, .04, level.accent, 'light')
      } else if (kind === 'villa' || kind === 'cafe') {
        box(x, h + .12, z, w * 1.028, .23, d * 1.03, kind === 'villa' ? '#aa614e' : '#e68b75')
        box(x, .12, front + .085, w * .95, .18, .24, '#cba090')
      } else if (tall) {
        box(x, h + .55, z, w * .58, 1.04, d * .56, '#6f6b86')
        if (!dim) part('round', [x, h + 1.63, z], [.12, 1.4, .12], '#f0b3bb', 'light')
      }
    }

    const trimTint = kind === 'club' ? '#ff66c9' : level.accent
    if (building.sign && w > 1.3) sign(building.sign, x, Math.min(h - .27, h * (tall ? .28 : .78)), front + .09, Math.min(w * .80, 6.0), trimTint)
  }

  for (const item of level.props) {
    const { x, z, kind } = item
    const s = item.scale ?? 1
    const yaw = item.rotation ?? 0
    const tint = item.color
    switch (kind) {
      case 'palm': {
        const height = 3.85 * s
        part('round', [x, height * .48, z], [.17 * s, height, .17 * s], tint ?? '#765244', 'solid', [.04, 0, -.06])
        for (let i = 1; !dim && i < 8; i++) part('round', [x + (i - 4) * .022 * s, i * height / 8, z], [.19 * s, .063 * s, .19 * s], '#976b51')
        const leaves = dim ? 7 : 10
        for (let i = 0; i < leaves; i++) {
          const bend = i % 3 * .073 - .22
          part('frond', [x + .10 * s, height, z], [1.82 * s, 1.72 * s, (1.55 + i % 3 * .24) * s],
            ['#3a7359', '#6c8b63', '#25554e'][i % 3]!, 'solid', [bend, yaw + i * Math.PI * 2 / leaves, 0])
        }
        break
      }
      case 'tree': {
        part('round', [x, .83 * s, z], [.20 * s, 1.8 * s, .20 * s], '#6f5147')
        part('ball', [x, 2.28 * s, z], [1.92 * s, 1.94 * s, 1.91 * s], tint ?? '#446a50')
        part('ball', [x + .43 * s, 2.39 * s, z + .19 * s], [1.39 * s, 1.47 * s, 1.32 * s], '#658464')
        break
      }
      case 'lamp': {
        part('round', [x, 1.43 * s, z], [.11 * s, 2.86 * s, .11 * s], '#515066')
        box(x + Math.sin(yaw) * .19 * s, 2.84 * s, z + Math.cos(yaw) * .19 * s, .24 * s, .087 * s, .51 * s, '#3b3047', 'solid', yaw)
        box(x + Math.sin(yaw) * .22 * s, 2.77 * s, z + Math.cos(yaw) * .22 * s, .19 * s, .082 * s, .31 * s, tint ?? '#ffcd93', 'light', yaw)
        break
      }
      case 'car':
      case 'yacht': {
        const boat = kind === 'yacht'
        const raised = boat ? -.15 : .17 * s
        const width = (boat ? 1.92 : 1.18) * s
        const length = (boat ? 4.9 : 2.40) * s
        box(x, raised + .22 * s, z, width, .40 * s, length, tint ?? (boat ? '#e7dfcf' : '#d45d77'), 'solid', yaw)
        box(x, raised + .59 * s, z, width * .79, .44 * s, length * .53, glass, 'solid', yaw)
        box(x, raised + .83 * s, z, width * .77, .064 * s, length * .57, boat ? pale : tint ?? '#e2809a', 'solid', yaw)
        if (boat) {
          const bow = length * .48
          part('cone', [x + Math.sin(yaw) * bow, raised + .23 * s, z + Math.cos(yaw) * bow],
            [width * .99, 1.25 * s, .44 * s], pale, 'solid', [Math.PI / 2, yaw, 0])
        } else {
          for (const along of [-1, 1]) {
            for (const side of [-1, 1]) {
              const px = side * width * .47
              const pz = along * length * .31
              part('round', [x + Math.cos(yaw) * px + Math.sin(yaw) * pz, .19 * s, z - Math.sin(yaw) * px + Math.cos(yaw) * pz],
                [.34 * s, .14 * s, .34 * s], '#22213a', 'solid', [0, yaw, Math.PI / 2])
            }
          }
          box(x + Math.sin(yaw) * length * .496, .44 * s, z + Math.cos(yaw) * length * .496, width * .66, .063 * s, .05 * s, '#ffcb95', 'light', yaw)
        }
        break
      }
      case 'crane': {
        box(x, 2.90 * s, z, .55 * s, 5.8 * s, .55 * s, tint ?? '#c79143')
        box(x + Math.cos(yaw) * 1.1 * s, 5.57 * s, z - Math.sin(yaw) * 1.1 * s, 4.5 * s, .39 * s, .29 * s, '#dfab59', 'solid', yaw)
        box(x + Math.cos(yaw) * 2.84 * s, 4.74 * s, z - Math.sin(yaw) * 2.84 * s, .045 * s, 1.22 * s, .045 * s, '#393545')
        box(x, 5.85 * s, z, .16 * s, .22 * s, .16 * s, '#ff6c65', 'light')
        break
      }
      case 'umbrella':
        part('round', [x, .84 * s, z], [.063 * s, 1.8 * s, .063 * s], '#ae9080')
        part('cone', [x, 1.82 * s, z], [1.78 * s, .55 * s, 1.78 * s], tint ?? '#ea9c6b')
        part('round', [x, .62 * s, z], [.80 * s, .12 * s, .80 * s], pale)
        break
      case 'planter':
        box(x, .23 * s, z, .70 * s, .46 * s, .70 * s, tint ?? '#b98971', 'solid', yaw)
        part('ball', [x, .63 * s, z], [.67 * s, .71 * s, .63 * s], '#507d56')
        break
      case 'bench':
        box(x, .33 * s, z, 1.14 * s, .105 * s, .40 * s, tint ?? '#cd916d', 'solid', yaw)
        box(x, .15 * s, z, .82 * s, .28 * s, .26 * s, '#5e4955', 'solid', yaw)
        break
      case 'antenna':
        part('round', [x, 1.00 * s, z], [.085 * s, 2 * s, .085 * s], '#e0c6ac')
        box(x, 1.7 * s, z, .66 * s, .10 * s, .08 * s, '#bca6a5', 'solid', yaw)
        part('ball', [x, 2.08 * s, z], [.17 * s, .17 * s, .17 * s], '#fa708d', 'light')
        break
      case 'awning':
        box(x, 1.86 * s, z, 1.7 * s, .18 * s, 1.14 * s, tint ?? '#c67385', 'solid', yaw)
        break
    }
  }

  if (theme !== 'facility' && theme !== 'wetland') {
    box(0, theme === 'rooftop' ? -16 : -1.9, -level.size.d / 2 - 39, 116, 2, 24, '#55506a', 'distant')
    const silhouette = ['#454560', '#5d4f68', '#5c4d6b', '#635970', '#52435e']
    const count = dim ? 16 : 24
    for (let i = 0; i < count; i++) {
      const seed = (i * 133 + 23) % 113
      const distance = level.size.d / 2 + 30 + (i % 4) * 5
      const x = (i - count / 2) * (dim ? 4.5 : 3.6)
      const z = -distance
      const h = 3.7 + seed / 8 + (theme === 'rooftop' ? 8 : 1)
      const y = theme === 'rooftop' ? -15 : -1.4
      const w = 2.3 + i % 4 * .42
      box(x, y + h / 2, z, w, h, w, silhouette[i % silhouette.length]!, 'distant')
      box(x, y + h + .64, z, w * .66, 1.28, w * .7, silhouette[i % silhouette.length]!, 'distant')
      if (seed % 5 === 0) box(x, y + h + 1.75, z, .10, 1.35, .10, '#f18da0', 'light')
      for (let row = 1; row < h - 1; row += dim ? 2.7 : 1.63) {
        box(x, y + row, z + w / 2, w * (row % 2 ? .53 : .68), .08, .045, row % 2 ? '#c4a39f' : '#eeb995', 'light')
      }
    }
  }
  if (theme === 'coast' || theme === 'estate' || theme === 'rooftop' || theme === 'marina' || theme === 'wetland') {
    part('ball', [32, 13, -79], [14, 14, 14], theme === 'wetland' ? '#f5d8a6' : '#ffb578', 'light')
  }

  for (const { shape, finish, pieces } of bins.values()) {
    const batch = new THREE.InstancedMesh(geometries[shape], finishes[finish], pieces.length)
    for (let i = 0; i < pieces.length; i++) {
      const piece = pieces[i]!
      batch.setMatrixAt(i, piece.matrix)
      batch.setColorAt(i, piece.color)
    }
    batch.computeBoundingSphere()
    batches.push(batch)
    root.add(batch)
  }

  return {
    update(seconds: number) {
      if (clock === seconds) return
      clock = seconds
      for (const material of extraMaterials) {
        if (material instanceof THREE.ShaderMaterial && material.uniforms.time) material.uniforms.time.value = seconds
      }
    },
    dispose() {
      root.removeFromParent()
      for (const batch of batches) batch.dispose()
      for (const geometry of [...Object.values(geometries), ...extraGeometries]) geometry.dispose()
      for (const material of [...Object.values(finishes), ...extraMaterials]) material.dispose()
      for (const texture of textures) texture.dispose()
    },
  }
}
