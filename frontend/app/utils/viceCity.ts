import * as THREE from 'three'

interface CityOptions {
  density: number
  pixelRatio: number
  particles: boolean
  animate: boolean
  camera: boolean
}

interface CityBox {
  x: number
  y: number
  z: number
  width: number
  height: number
  depth: number
  color: number
}

const noise = /* glsl */ `
float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}
float noise2(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i), hash(i + vec2(1., 0.)), f.x),
    mix(hash(i + vec2(0., 1.)), hash(i + vec2(1., 1.)), f.x), f.y
  );
}
`

const sky = /* glsl */ `
uniform float time;
varying vec3 direction;
${noise}
void main() {
  vec3 ray = normalize(direction);
  vec3 sun = normalize(vec3(.40, .17, -1.));
  float horizon = max(ray.y, 0.);
  float sunDistance = length(ray - sun);
  vec3 shade = mix(vec3(.46, .09, .24), vec3(.057, .024, .135), smoothstep(.025, .60, horizon));
  shade += vec3(.36, .045, .080) * exp(-9. * abs(horizon - .18));
  shade += vec3(.76, .18, .035) * exp(-4.1 * sunDistance) * (1. - smoothstep(.35, .74, horizon));
  shade += vec3(.58, .10, .062) * exp(-18. * sunDistance);
  float disc = 1. - smoothstep(.124, .129, sunDistance);
  float strata = mix(.68, 1., smoothstep(.18, .32, fract((ray.y - .03) * 39.)));
  float banded = mix(strata, 1., smoothstep(.13, .23, horizon));
  shade = mix(shade, mix(vec3(1., .47, .29), vec3(1., .85, .54), horizon * 3.),
    disc * banded);
  vec2 cloudUv = vec2(ray.x * 8. + time * .025, horizon * 31.);
  float cloudShape = .66 * noise2(cloudUv) + .24 * noise2(cloudUv * 2.1)
    + .10 * noise2(cloudUv * 5.4);
  float cloud = smoothstep(.47, .69, cloudShape) * smoothstep(.075, .20, horizon)
    * (1. - smoothstep(.38, .66, horizon));
  shade = mix(shade, vec3(.19, .043, .162) + vec3(.44, .12, .16) * exp(-3.8 * sunDistance),
    cloud * .78);
  shade += vec3(.13, .022, .035) * smoothstep(.44, .67, cloudShape) * cloud;
  shade += (hash(gl_FragCoord.xy) - .5) * .012;
  gl_FragColor = vec4(shade, 1.);
}
`

const water = /* glsl */ `
uniform float time;
varying vec3 worldPosition;
${noise}
void main() {
  vec2 p = worldPosition.xz;
  float distanceToShore = max(0., p.y + 49.);
  float swell = sin(p.y * 1.38 + sin(p.x * .23 - time * .47) * 1.35 + time * .86);
  float crossWave = sin(p.y * 2.9 - p.x * .41 + time * 1.1);
  float rippleShape = .66 * swell + .34 * crossWave;
  float ripples = smoothstep(.45, .92, rippleShape) * (.31 + .69 * noise2(vec2(p.x * .29, p.y * .72)));
  float edge = exp(-distanceToShore * .042);
  float drift = swell * 1.2 + noise2(vec2(p.x * .12, p.y * .84 - time * .36)) * 4.;
  float sunset = exp(-abs(p.x - 28. + drift) * .061) * (.45 + .55 * edge);
  float hotel = exp(-abs(p.x - 1. + drift) * .31) * edge;
  float harbor = exp(-abs(p.x + 25. + drift) * .20) * edge;
  float pier = exp(-abs(p.x - 44. + drift) * .41) * edge;
  vec3 shade = mix(vec3(.027, .022, .078), vec3(.16, .049, .18), edge);
  shade += (ripples * .85 + .11) * (vec3(.88, .25, .16) * sunset
    + vec3(.80, .09, .39) * hotel + vec3(.09, .69, .69) * harbor
    + vec3(.18, .43, .66) * pier);
  shade += vec3(.12, .039, .15) * ripples * (.38 + .62 * edge);
  gl_FragColor = vec4(shade, 1.);
}
`

const lights = [0xffb06c, 0xff6db6, 0x64f6f1, 0x9fa4ff, 0xffdcaa]
const facades = [0x211933, 0x2c2143, 0x32243f, 0x241934, 0x322047, 0x3b2748]

function seededRandom(seed: number) {
  return () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0
    return seed / 4294967296
  }
}

function cityGeometry(scene: THREE.Scene, density: number) {
  const random = seededRandom(8026)
  const architecture: CityBox[] = []
  const lamps: CityBox[] = []
  const windows: CityBox[] = []
  const add = (list: CityBox[], x: number, y: number, z: number, width: number, height: number, depth: number, color: number) => {
    list.push({ x, y, z, width, height, depth, color })
  }

  const boulevard = -48
  add(architecture, 0, -.08, -100, 265, 1.2, 103, 0x241731)
  add(architecture, 0, .63, boulevard, 255, .3, 1.8, 0x46234a)
  add(lamps, 0, .77, boulevard + .85, 255, .035, .045, 0xff74a4)
  add(architecture, 30, -.06, 16, 41, .68, 32, 0x25162d)
  add(architecture, -33, -.08, 15, 46, .6, 39, 0x25162d)
  add(lamps, 24.7, .29, .09, 30.2, .045, .055, 0x784456)
  add(lamps, -24.7, .25, -4.37, 28.4, .045, .055, 0x784456)

  function tower(x: number, z: number, width: number, height: number, depth: number, signature = false) {
    const walls = facades[Math.floor(random() * facades.length)]!
    const glow = lights[Math.floor(random() * lights.length)]!
    const podium = .5 + random() * 1.8
    const crown = (.6 + random() * 1.6) * (signature ? 2.3 : 1)
    const baseY = .48

    add(architecture, x, baseY + height / 2, z, width, height, depth, walls)
    add(architecture, x, baseY + podium / 2, z, width * 1.22, podium, depth * 1.14, 0x241938)
    add(architecture, x, baseY + height + crown / 2, z, width * .77, crown, depth * .73, walls)
    add(architecture, x, baseY + height + crown, z, width * .52, crown * .6, depth * .53, 0x25172d)
    add(architecture, x, baseY + height * .64, z + depth / 2, width + .1, .13, .14, 0x503052)
    add(lamps, x, baseY + height, z + depth / 2 + .02, width, .085, .06, glow)
    add(lamps, x, baseY + podium, z + depth * .57 + .02, width * 1.22, .055, .065, glow)
    if (signature || random() > .74) {
      add(lamps, x - width / 2 + .16, baseY + height / 2, z + depth / 2 + .05, .075, height * .95, .04, glow)
      add(lamps, x + width / 2 - .16, baseY + height / 2, z + depth / 2 + .05, .075, height * .95, .04, glow)
      add(lamps, x, baseY + height + crown, z + depth * .365 + .03, width * .77, .10, .05, glow)
      add(architecture, x, baseY + height + crown * 1.84, z, .13, crown * 1.5, .13, 0x322347)
      add(lamps, x, baseY + height + crown * 2.6, z, .20, .17, .20, 0xff4e74)
    }

    const floors = Math.floor((height - podium - .8) / 1.02)
    const columns = Math.max(2, Math.floor(width / .59))
    for (let floor = 0; floor < floors; floor++) {
      const y = baseY + podium + (floor + .65) * .98
      const floorLit = random() > .24
      for (let column = 0; column < columns; column++) {
        if (random() < (floorLit ? .32 : .74)) continue
        const wx = x + ((column + .5) / columns - .5) * width * .92
        const color = random() < .35 ? glow : 0xfeb481
        add(windows, wx, y, z + depth / 2 + .018, width / columns * .44, .13 + random() * .18, .047, color)
      }
      if (!floorLit || density < .65) continue
      for (let row = 0; row < 4; row++) {
        const wz = z + ((row + .5) / 4 - .5) * depth * .83
        if (random() > .29) add(windows, x - width / 2 - .015, y, wz, .042, .22, depth * .069, glow)
        if (random() > .58) add(windows, x + width / 2 + .015, y, wz, .042, .20, depth * .07, glow)
      }
    }
  }

  for (let row = 0; row < (density >= .8 ? 3 : 2); row++) {
    const spacing = row === 0 ? 6.9 : 8.4
    const z = -57 - 18 * row
    for (let i = -14; i <= 14; i++) {
      if (row === 0 && [0, 3, 4, 6].includes(i)) continue
      if (row > 0 && density < .65 && i % 2) continue
      const x = i * spacing + row * 2.1 + random() * 1.3
      const height = 3.2 + random() ** 1.6 * (row === 0 ? 13.1 : 17)
      tower(x, z - random() * 5.8, 2.2 + random() * 3.4, height, 2.7 + random() * 4.3)
    }
  }

  tower(1, -52, 8, 12.4, 6.8, true)
  tower(19, -59, 5.8, 19.4, 5.8, true)
  tower(29, -58, 4.7, 16.5, 5.5, true)
  tower(44, -52.8, 6.6, 10, 6.1, true)
  tower(-24, -55, 5.3, 14.6, 6.2, true)
  for (let i = -22; i <= 22; i++) {
    const x = i * 4.1
    add(architecture, x, 1.45, boulevard - .4, .10, 1.48, .10, 0x312546)
    add(architecture, x + .16, 2.18, boulevard - .4, .39, .085, .10, 0x3b2954)
    add(lamps, x + .30, 2.13, boulevard - .4, .23, .07, .12, i % 3 ? 0xffae78 : 0x65e1f3)
    add(lamps, x + .47, .75, boulevard + .1, 1.2, .025, .06, i % 3 ? 0xc760b9 : 0x5cd5dc)
  }

  const boxGeometry = new THREE.BoxGeometry()
  const paneGeometry = new THREE.PlaneGeometry()
  const model = new THREE.Object3D()
  const tint = new THREE.Color()
  for (const [list, geometry, material] of [
    [architecture, boxGeometry, new THREE.MeshLambertMaterial({ color: 0xffffff })],
    [windows, paneGeometry, new THREE.MeshBasicMaterial({ color: 0xffffff, opacity: .85, transparent: true, depthWrite: false, side: THREE.DoubleSide, forceSinglePass: true })],
    [lamps, boxGeometry, new THREE.MeshBasicMaterial({ color: 0xffffff })],
  ] as const) {
    const mesh = new THREE.InstancedMesh(geometry, material, list.length)
    list.forEach((box, index) => {
      const sidePane = geometry === paneGeometry && box.width < box.depth
      model.position.set(box.x, box.y, box.z)
      model.rotation.y = sidePane ? Math.PI / 2 : 0
      model.scale.set(sidePane ? box.depth : box.width, box.height, box.depth)
      model.updateMatrix()
      mesh.setMatrixAt(index, model.matrix)
      mesh.setColorAt(index, tint.setHex(box.color))
    })
    mesh.instanceMatrix.needsUpdate = true
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true
    scene.add(mesh)
  }
}

function waterfrontLandmarks(scene: THREE.Scene) {
  const concrete = new THREE.MeshLambertMaterial({ color: 0x452345 })
  const coral = new THREE.MeshBasicMaterial({ color: 0xff7fae })
  const turquoise = new THREE.MeshBasicMaterial({ color: 0x6af4ee })
  const columns = new THREE.CylinderGeometry(.12, .52, 6.7, 7)
  const column = new THREE.Mesh(columns, concrete)
  column.position.set(-7.5, 3.57, -48.2)
  scene.add(column)

  const lantern = new THREE.Mesh(new THREE.CylinderGeometry(1.4, .31, 1.5, 12), concrete)
  lantern.position.set(-7.5, 7.37, -48.2)
  scene.add(lantern)
  const rail = new THREE.Mesh(new THREE.TorusGeometry(1.27, .065, 5, 24), turquoise)
  rail.position.set(-7.5, 7.84, -48.2)
  rail.rotation.x = Math.PI / 2
  scene.add(rail)

  const arch = new THREE.CatmullRomCurve3(
    [
      [-22.7, .76, -37.5],
      [-20.3, 2.3, -39.2],
      [-16.8, 3.7, -42],
      [-13, 2.4, -44.9],
      [-10.9, .76, -47.6],
    ].map(([x, y, z]) => new THREE.Vector3(x, y, z)),
  )
  const bridge = new THREE.Mesh(new THREE.TubeGeometry(arch, 22, .085, 5, false), coral)
  scene.add(bridge)

  const supports: THREE.Vector3[] = []
  for (let i = 0; i <= 12; i++) {
    const point = arch.getPoint(i / 12)
    supports.push(point, new THREE.Vector3(point.x, .44, point.z))
  }
  scene.add(new THREE.LineSegments(
    new THREE.BufferGeometry().setFromPoints(supports),
    new THREE.LineBasicMaterial({ color: 0x9f5080 }),
  ))
  const deck = new THREE.Mesh(new THREE.TubeGeometry(new THREE.LineCurve3(
    new THREE.Vector3(-22.9, .43, -37.4),
    new THREE.Vector3(-10.7, .43, -47.8),
  ), 1, .18, 5, false), concrete)
  scene.add(deck)
}

function palmGeometry(scene: THREE.Scene) {
  const bark = new THREE.MeshLambertMaterial({ color: 0x29162f })
  const veins = new THREE.LineBasicMaterial({ color: 0x483052 })
  const leaf = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide })
  const random = seededRandom(217)
  const palmPositions = [
    { x: 11.6, z: 6.1, scale: 1.04, lean: -.96 },
    { x: 14.2, z: 4.5, scale: .69, lean: .6 },
    { x: -14.3, z: 2, scale: .91, lean: .9 },
    { x: -17.5, z: -1, scale: .61, lean: -.63 },
    { x: 23, z: -17, scale: .56, lean: -.9 },
  ]

  for (const { x, z, scale, lean } of palmPositions) {
    const palm = new THREE.Group()
    palm.position.set(x, -.13, z)
    palm.scale.setScalar(scale)
    const tip = new THREE.Vector3(lean, 6.7, -.42)
    const curve = new THREE.CatmullRomCurve3([
      new THREE.Vector3(0, 0, 0),
      new THREE.Vector3(lean * .17, 2.3, -.05),
      new THREE.Vector3(lean * .64, 4.9, -.16),
      tip,
    ])
    palm.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 12, .12, 5, false), bark))

    const bladeVertices: number[] = []
    const bladeColors: number[] = []
    const veinVertices: number[] = []
    for (let branch = 0; branch < 11; branch++) {
      const angle = branch * Math.PI * 2 / 11 + random() * .3
      const length = 1.6 + random() * 1.7
      const lift = branch % 3 === 0 ? 1.23 : .74
      const bladeTint = new THREE.Color(branch % 3 === 0 ? 0x46324f : 0x24192f)
      const at = (t: number, side = 0): [number, number, number] => {
        const reach = t * length
        const bend = Math.sin(t * Math.PI) * lift - t * t * (.55 + length * .11)
        return [
          tip.x + Math.cos(angle) * reach - Math.sin(angle) * side,
          tip.y + bend - Math.abs(side) * .19,
          tip.z + Math.sin(angle) * reach + Math.cos(angle) * side,
        ]
      }
      for (let segment = 0; segment < 12; segment++) {
        const t = segment / 12
        const next = (segment + 1) / 12
        const width = Math.sin(t * Math.PI) * .38
        veinVertices.push(...at(t), ...at(next))
        for (const side of [-1, 1]) {
          bladeVertices.push(...at(t), ...at(t + .054, width * side), ...at(next))
          bladeColors.push(bladeTint.r, bladeTint.g, bladeTint.b, bladeTint.r, bladeTint.g, bladeTint.b, bladeTint.r, bladeTint.g, bladeTint.b)
        }
      }
    }
    const veinGeometry = new THREE.BufferGeometry()
    veinGeometry.setAttribute('position', new THREE.Float32BufferAttribute(veinVertices, 3))
    palm.add(new THREE.LineSegments(veinGeometry, veins))
    const blades = new THREE.BufferGeometry()
    blades.setAttribute('position', new THREE.Float32BufferAttribute(bladeVertices, 3))
    blades.setAttribute('color', new THREE.Float32BufferAttribute(bladeColors, 3))
    palm.add(new THREE.Mesh(blades, leaf))
    scene.add(palm)
  }
}

function atmosphere(scene: THREE.Scene, time: { value: number }, density: number) {
  const particles = new THREE.BufferGeometry()
  const random = seededRandom(1185)
  const positions: number[] = []
  for (let i = 0; i < Math.round(38 * density); i++) {
    positions.push((random() - .5) * 101, .85 + random() * 16, -49 + random() * 55)
  }
  particles.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
  scene.add(new THREE.Points(particles, new THREE.ShaderMaterial({
    transparent: true,
    depthWrite: false,
    uniforms: { time },
    vertexShader: /* glsl */ `
      uniform float time;
      varying float intensity;
      void main() {
        vec3 p = position;
        p.x += 1.4 * sin(time * .27 + position.y);
        p.y += .4 * cos(time * .43 + position.x);
        vec4 view = modelViewMatrix * vec4(p, 1.);
        gl_Position = projectionMatrix * view;
        gl_PointSize = clamp(60. / -view.z, 1., 3.);
        intensity = .28 + .24 * sin(position.x + time * .91);
      }
    `,
    fragmentShader: /* glsl */ `
      varying float intensity;
      void main() {
        float radius = length(gl_PointCoord - .5);
        gl_FragColor = vec4(1., .68, .63, (1. - smoothstep(.08, .5, radius)) * intensity);
      }
    `,
  })))
}

export function createViceCity(canvas: HTMLCanvasElement, options: CityOptions): { dispose(): void } {
  const renderer = new THREE.WebGLRenderer({ canvas, powerPreference: 'low-power', antialias: false, alpha: false })
  const density = Math.max(.35, Math.min(options.density, 1))
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(42, 1, .18, 295)
  const focus = new THREE.Vector3(3.7, 11, -45)
  const time = { value: 0 }
  scene.fog = new THREE.FogExp2(0x673b64, .0103)
  scene.add(new THREE.HemisphereLight(0xff9cbd, 0x604073, 1.55))
  const sunLight = new THREE.DirectionalLight(0xff9575, 1.05)
  sunLight.position.set(24, 38, -57)
  scene.add(sunLight)

  const skyDome = new THREE.Mesh(new THREE.SphereGeometry(230, 28, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide,
    depthWrite: false,
    uniforms: { time },
    vertexShader: /* glsl */ `
      varying vec3 direction;
      void main() {
        direction = position;
        gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.);
      }
    `,
    fragmentShader: sky,
  }))
  skyDome.renderOrder = -2
  scene.add(skyDome)

  const ocean = new THREE.Mesh(new THREE.PlaneGeometry(450, 170), new THREE.ShaderMaterial({
    uniforms: { time },
    vertexShader: /* glsl */ `
      varying vec3 worldPosition;
      void main() {
        vec4 world = modelMatrix * vec4(position, 1.);
        worldPosition = world.xyz;
        gl_Position = projectionMatrix * viewMatrix * world;
      }
    `,
    fragmentShader: water,
  }))
  ocean.rotation.x = -Math.PI / 2
  ocean.position.set(0, -.2, -26)
  scene.add(ocean)

  cityGeometry(scene, density)
  waterfrontLandmarks(scene)
  palmGeometry(scene)
  if (options.particles) atmosphere(scene, time, density)

  const target = new THREE.Vector2()
  const pointer = new THREE.Vector2()
  const minimumInterval = density >= .8 ? 29 : 38
  let last = 0
  let request = 0
  let visible = true
  let disposed = false
  let contextLost = false

  function paint() {
    const move = options.animate && options.camera
    const wander = move ? Math.sin(time.value * .16) * .77 : 0
    camera.position.set(wander + pointer.x * .66, 6.1 + pointer.y * .34, 27.2)
    camera.lookAt(focus.x + pointer.x * 2.15, focus.y + pointer.y * .8, focus.z)
    skyDome.position.copy(camera.position)
    renderer.render(scene, camera)
  }

  function resize() {
    if (disposed || contextLost || !canvas.clientWidth || !canvas.clientHeight) return
    const pixelBudget = 2_450_000
    const ratio = Math.min(devicePixelRatio || 1, Math.max(.5, options.pixelRatio), Math.sqrt(pixelBudget / (canvas.clientWidth * canvas.clientHeight)))
    renderer.setPixelRatio(ratio)
    renderer.setSize(canvas.clientWidth, canvas.clientHeight, false)
    camera.aspect = canvas.clientWidth / canvas.clientHeight
    camera.fov = camera.aspect < .85 ? 49 : 42
    camera.updateProjectionMatrix()
    if (!document.hidden && visible) paint()
  }

  function update(stamp: number) {
    request = 0
    if (disposed || contextLost || document.hidden || !visible) return
    if (!last) last = stamp - minimumInterval
    if (stamp - last >= minimumInterval) {
      time.value += Math.min(stamp - last, 100) / 1000
      last = stamp
      pointer.lerp(target, .055)
      paint()
    }
    request = requestAnimationFrame(update)
  }

  function visibility() {
    if (request) cancelAnimationFrame(request)
    request = 0
    last = 0
    if (!disposed && !contextLost && !document.hidden && visible) {
      if (options.animate) request = requestAnimationFrame(update)
      else paint()
    }
  }

  function parallax(event: PointerEvent) {
    if (event.pointerType !== 'mouse' || !visible || contextLost) return
    const x = THREE.MathUtils.clamp(event.clientX / window.innerWidth, 0, 1) * 2 - 1
    const y = THREE.MathUtils.clamp(event.clientY / window.innerHeight, 0, 1) * 2 - 1
    target.set(x, -y)
  }

  function center() {
    target.set(0, 0)
  }

  function loseContext(event: Event) {
    event.preventDefault()
    contextLost = true
    canvas.dataset.webglLost = 'true'
    visibility()
  }

  function restoreContext() {
    contextLost = false
    delete canvas.dataset.webglLost
    resize()
    visibility()
  }

  const size = new ResizeObserver(resize)
  const intersection = new IntersectionObserver(([entry]) => {
    visible = entry?.isIntersecting ?? false
    visibility()
  })
  size.observe(canvas)
  intersection.observe(canvas)
  document.addEventListener('visibilitychange', visibility)
  canvas.addEventListener('webglcontextlost', loseContext)
  canvas.addEventListener('webglcontextrestored', restoreContext)
  if (options.animate && options.camera) {
    window.addEventListener('pointermove', parallax, { passive: true })
    window.addEventListener('blur', center)
  }
  resize()
  visibility()

  return {
    dispose() {
      disposed = true
      visibility()
      size.disconnect()
      intersection.disconnect()
      document.removeEventListener('visibilitychange', visibility)
      canvas.removeEventListener('webglcontextlost', loseContext)
      canvas.removeEventListener('webglcontextrestored', restoreContext)
      window.removeEventListener('pointermove', parallax)
      window.removeEventListener('blur', center)
      delete canvas.dataset.webglLost
      const geometries = new Set<THREE.BufferGeometry>()
      const materials = new Set<THREE.Material>()
      scene.traverse((object) => {
        if (object instanceof THREE.InstancedMesh) object.dispose()
        if (!(object instanceof THREE.Mesh || object instanceof THREE.Line || object instanceof THREE.Points)) return
        geometries.add(object.geometry)
        if (Array.isArray(object.material)) object.material.forEach(material => materials.add(material))
        else materials.add(object.material)
      })
      geometries.forEach(geometry => geometry.dispose())
      materials.forEach(material => material.dispose())
      scene.clear()
      renderer.dispose()
    },
  }
}
