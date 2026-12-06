import * as THREE from 'three'
import type { Pose, Renderer, WorldLevel } from './types'
import { buildScenery } from './scenery'
import { createWorldActor } from './actors'
import { TALK_RADIUS } from './movement'

interface Options { density: number; pixelRatio: number; reduced: boolean; animate: boolean; camera: boolean; particles: boolean }

export function createThreeWorld(canvas: HTMLCanvasElement, level: WorldLevel, options: Options): Renderer {
  const context = canvas.getContext('webgl2', { alpha: false, antialias: options.density >= .85, powerPreference: 'low-power' })
  if (!context) throw new Error('WebGL 2 is unavailable.')
  const renderer = new THREE.WebGLRenderer({ canvas, context })
  renderer.outputColorSpace = THREE.SRGBColorSpace
  renderer.toneMapping = THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = 1.35
  const scene = new THREE.Scene()
  scene.background = new THREE.Color(level.sky)
  scene.fog = new THREE.FogExp2(level.haze, level.theme === 'facility' ? .025 : .017)
  const dome = new THREE.Mesh(new THREE.SphereGeometry(133, 28, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    uniforms: { lower: { value: new THREE.Color(level.haze) }, upper: { value: new THREE.Color(level.sky).multiplyScalar(.56) } },
    vertexShader: 'varying vec3 dome; void main(){ dome=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
    fragmentShader: `
      varying vec3 dome; uniform vec3 lower; uniform vec3 upper;
      void main(){
        float ramp = smoothstep(-.08,.61,dome.y);
        vec3 color = mix(lower,upper,ramp) * (.90 + .10 * cos(dome.x * 2.2));
        gl_FragColor=vec4(color,1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }
    `,
  }))
  dome.renderOrder = -1
  scene.add(dome)
  const camera = new THREE.PerspectiveCamera(54, 1, .25, 155)
  const fill = new THREE.HemisphereLight('#eee4ff', '#3d395a', 2.05)
  const sun = new THREE.DirectionalLight(level.light, 2.55)
  sun.position.set(-12, 18, 10)
  const rim = new THREE.DirectionalLight(level.accent, .72)
  rim.position.set(9, 5, -11)
  scene.add(fill, sun, rim)
  const scenery = buildScenery(scene, level, options.density)
  const agent = createWorldActor('agent')
  const informant = createWorldActor('informant')
  scene.add(agent.group, informant.group)
  const marker = new THREE.Mesh(new THREE.RingGeometry(TALK_RADIUS - .08, TALK_RADIUS, 52),
    new THREE.MeshBasicMaterial({ color: '#69f7eb', transparent: true, opacity: .56, side: THREE.DoubleSide, depthWrite: false }))
  marker.rotation.x = -Math.PI / 2
  marker.position.set(level.informant.x, .16, level.informant.z)
  scene.add(marker)
  const locator = new THREE.Mesh(new THREE.OctahedronGeometry(.27), new THREE.MeshBasicMaterial({ color: '#9affef' }))
  locator.position.set(level.informant.x, 2.95, level.informant.z)
  scene.add(locator)

  let dust: THREE.Points<THREE.BufferGeometry, THREE.PointsMaterial> | undefined
  if (options.particles && !options.reduced) {
    const count = Math.round(125 * options.density)
    const values = new Float32Array(count * 3)
    for (let n = 0; n < count; n++) {
      values[n * 3] = (Math.sin(n * 847.65) * .5) * (level.size.w + 5)
      values[n * 3 + 1] = 1.1 + (n * 7 % 47) * .11
      values[n * 3 + 2] = (Math.sin(n * 97.13) * .5) * (level.size.d + 5)
    }
    const geometry = new THREE.BufferGeometry()
    geometry.setAttribute('position', new THREE.BufferAttribute(values, 3))
    dust = new THREE.Points(geometry, new THREE.PointsMaterial({
      color: level.light, size: .05, opacity: .61, transparent: true, depthWrite: false,
    }))
    scene.add(dust)
  }

  const target = new THREE.Vector3()
  const position = new THREE.Vector3()
  const look = new THREE.Vector3()
  let first = true

  function occluded(pose: Pose, eye: THREE.Vector3) {
    for (let n = 1; n <= 20; n++) {
      const fraction = n / 20
      const x = pose.x + (eye.x - pose.x) * fraction
      const z = pose.z + (eye.z - pose.z) * fraction
      const y = 1 + (eye.y - 1) * fraction
      if (level.blocks.some(block => y < block.h + .35
        && Math.abs(x - block.x) < block.w / 2 + .25
        && Math.abs(z - block.z) < block.d / 2 + .25)) return true
    }
    return false
  }

  function resize(width: number, height: number) {
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, options.pixelRatio, Math.sqrt(2_450_000 / Math.max(1, width * height))))
    renderer.setSize(Math.max(1, width), Math.max(1, height), false)
    camera.aspect = width / Math.max(1, height)
    camera.fov = camera.aspect < .85 ? 64 : 54
    camera.updateProjectionMatrix()
  }
  function draw(pose: Pose, time: number, delta: number) {
    agent.update({ ...pose, time, reduced: options.reduced })
    informant.update({ ...level.informant, heading: 0, moving: false, time, reduced: options.reduced || !options.animate })
    if (options.animate && !options.reduced) {
      scenery.update(time)
      locator.rotation.y = time * .9
      locator.position.y = 2.95 + Math.sin(time * 2.1) * .16
      if (dust) dust.position.x = Math.sin(time * .13) * 1.4
    }
    marker.material.opacity = Math.hypot(pose.x - level.informant.x, pose.z - level.informant.z) <= TALK_RADIUS ? .9 : .31
    const distance = level.camera?.distance ?? 8
    const height = level.camera?.height ?? 6.4
    const offset = options.camera && !options.reduced ? .65 : 0
    position.set(pose.x + offset, height, pose.z + distance)
    if (occluded(pose, position)) {
      position.set(pose.x, height + 1.3, pose.z + 2.8)
      if (occluded(pose, position)) position.set(pose.x, height + 1.3, pose.z + .35)
      target.set(pose.x, .95, pose.z - .67)
    } else {
      target.set(pose.x, .95, pose.z - 2.3)
    }
    const weight = first || options.reduced ? 1 : 1 - Math.exp(-12 * Math.max(.001, delta))
    camera.position.lerp(position, weight)
    if (occluded(pose, camera.position)) camera.position.copy(position)
    dome.position.copy(camera.position)
    look.lerp(target, weight)
    camera.lookAt(look)
    first = false
    renderer.render(scene, camera)
  }

  return {
    resize, draw,
    dispose() {
      scenery.dispose()
      agent.dispose()
      informant.dispose()
      marker.geometry.dispose()
      marker.material.dispose()
      locator.geometry.dispose()
      locator.material.dispose()
      dome.geometry.dispose()
      dome.material.dispose()
      dust?.geometry.dispose()
      dust?.material.dispose()
      scene.clear()
      renderer.dispose()
    },
  }
}
