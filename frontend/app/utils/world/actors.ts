import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

type ActorKind = 'agent' | 'informant'
type ActorPose = {
  x: number
  z: number
  heading: number
  moving: boolean
  time: number
  reduced: boolean
}

const thighLength = .395
const shinLength = .405
const hipHeight = .904
const footHeight = .105

export function createWorldActor(kind: ActorKind) {
  const agent = kind === 'agent'
  const group = new THREE.Group()
  group.name = agent ? 'Field agent' : 'The Informant'
  const hips = new THREE.Group()
  const torso = new THREE.Group()
  const head = new THREE.Group()
  group.add(hips)
  hips.add(torso)
  torso.add(head)
  head.position.set(0, .679, .012)

  const geometry = {
    box: new THREE.BoxGeometry(1, 1, 1),
    round: new THREE.SphereGeometry(.5, 8, 5),
    taper: new THREE.CylinderGeometry(.53, .43, 1, 8),
    hex: new THREE.CylinderGeometry(.5, .5, 1, 6),
    gem: new THREE.OctahedronGeometry(.5),
  }

  function shaded(emission?: string, metalness = 0) {
    return new THREE.MeshStandardMaterial({
      vertexColors: true, roughness: metalness ? .34 : .78, metalness,
      emissive: emission ?? '#000000', emissiveIntensity: emission ? .58 : 0,
    })
  }

  const paint = {
    cloth: agent ? '#e5b480' : '#24223c',
    clothShade: agent ? '#bb5e46' : '#15182e',
    cuff: agent ? '#512d42' : '#49304e',
    pants: agent ? '#29354e' : '#28253e',
    knee: agent ? '#37476a' : '#343149',
    sole: agent ? '#f3dba4' : '#635275',
    leather: '#161a2d',
    skin: agent ? '#b46b54' : '#9d6772',
    hair: agent ? '#332137' : '#222032',
    seam: agent ? '#ff8864' : '#d889c5',
    signal: '#87f5e9',
    metal: '#966d76',
    visor: '#171d36',
    lens: agent ? '#bf7655' : '#9bdddf',
  }
  const materials = {
    fabric: shaded(),
    hardware: shaded(undefined, .4),
    seam: shaded(agent ? '#c34426' : '#8e375f'),
    signal: shaded('#24dccd'),
    lens: shaded(agent ? '#782e3c' : '#306063', .24),
  }

  type Shape = keyof typeof geometry
  type Pigment = keyof typeof paint
  type Material = keyof typeof materials
  const stamps = new Map<THREE.Group, Map<Material, THREE.BufferGeometry[]>>()
  const batches: THREE.BufferGeometry[] = []
  const matrix = new THREE.Matrix4()
  const position = new THREE.Vector3()
  const scale = new THREE.Vector3()
  const quaternion = new THREE.Quaternion()
  const euler = new THREE.Euler()
  const color = new THREE.Color()

  function stamp(
    parent: THREE.Group, pigment: Pigment, shape: Shape,
    x: number, y: number, z: number, width: number, height: number, depth: number,
    rx = 0, ry = 0, rz = 0,
  ) {
    let byMaterial = stamps.get(parent)
    if (!byMaterial) stamps.set(parent, byMaterial = new Map())
    const surface = pigment === 'signal' || pigment === 'seam' || pigment === 'lens' ? pigment
      : pigment === 'visor' || pigment === 'metal' ? 'hardware' : 'fabric'
    let parts = byMaterial.get(surface)
    if (!parts) byMaterial.set(surface, parts = [])
    position.set(x, y, z)
    scale.set(width, height, depth)
    quaternion.setFromEuler(euler.set(rx, ry, rz))
    const transformed = geometry[shape].index ? geometry[shape].toNonIndexed() : geometry[shape].clone()
    color.set(paint[pigment])
    const colors = new Float32Array(transformed.getAttribute('position').count * 3)
    for (let i = 0; i < colors.length; i += 3) {
      colors[i] = color.r
      colors[i + 1] = color.g
      colors[i + 2] = color.b
    }
    transformed.setAttribute('color', new THREE.BufferAttribute(colors, 3))
    parts.push(transformed.applyMatrix4(matrix.compose(position, quaternion, scale)))
  }

  stamp(hips, 'pants', 'round', 0, -.015, 0, .41, .29, .255)
  stamp(torso, 'clothShade', 'taper', 0, .265, 0, .49, .49, .308)
  stamp(torso, 'cloth', 'taper', 0, .318, 0, .509, .496, .314)
  stamp(torso, 'cuff', 'taper', 0, .076, 0, .446, .06, .312)
  stamp(torso, 'cloth', 'round', 0, .516, 0, .538, .204, .322)
  stamp(torso, 'leather', 'taper', 0, .599, .01, .241, .124, .22)
  stamp(torso, 'skin', 'round', 0, .66, .015, .149, .16, .14)

  if (agent) {
    stamp(torso, 'clothShade', 'box', 0, .31, .163, .107, .36, .012)
    stamp(torso, 'metal', 'box', -.012, .325, .171, .013, .335, .018)
    stamp(torso, 'metal', 'box', -.011, .463, .185, .024, .048, .016, 0, 0, .1)
    for (const side of [-1, 1]) {
      stamp(torso, 'clothShade', 'box', side * .107, .496, .147, .098, .179, .038, -.16, side * .24, side * .23)
      stamp(torso, 'seam', 'box', side * .132, .227, .158, .11, .023, .025, 0, side * .17, -side * .28)
      stamp(torso, 'clothShade', 'box', side * .175, .51, -.134, .121, .092, .041, -.04, -side * .25)
      stamp(torso, 'seam', 'box', side * .166, .345, -.14, .095, .037, .018, 0, 0, -side * .4)
    }
    stamp(torso, 'clothShade', 'gem', 0, .393, -.169, .229, .233, .023)
    stamp(torso, 'cuff', 'hex', 0, .391, -.179, .146, .018, .141, Math.PI / 2)
    stamp(torso, 'signal', 'box', -.029, .375, -.193, .024, .08, .014, 0, 0, .52)
    stamp(torso, 'seam', 'box', .029, .375, -.193, .024, .08, .014, 0, 0, -.52)

    stamp(head, 'skin', 'round', 0, .142, .006, .27, .31, .247)
    stamp(head, 'skin', 'round', 0, .114, .055, .209, .203, .209)
    stamp(head, 'hair', 'round', 0, .224, -.027, .288, .194, .26)
    stamp(head, 'hair', 'round', .028, .265, .017, .232, .111, .178, .24, -.36, -.27)
    stamp(head, 'cuff', 'round', .057, .271, .035, .153, .051, .124, .2, -.32, -.29)
    stamp(head, 'skin', 'gem', 0, .149, .136, .062, .066, .05)
    for (const side of [-1, 1]) {
      stamp(head, 'skin', 'round', side * .124, .128, -.004, .056, .088, .043)
      stamp(head, 'visor', 'box', side * .058, .179, .11, .111, .059, .031, -.09, -side * .36)
      stamp(head, 'lens', 'box', side * .058, .179, .128, .091, .038, .012, -.09, -side * .36)
      stamp(head, 'visor', 'box', side * .117, .183, .047, .021, .018, .122, 0, side * .11)
    }
    stamp(head, 'visor', 'box', 0, .177, .131, .04, .016, .016)
    stamp(head, 'signal', 'box', -.144, .114, -.01, .017, .037, .025)
  } else {
    stamp(torso, 'clothShade', 'taper', 0, -.076, -.019, .508, .278, .32)
    for (const side of [-1, 1]) {
      stamp(torso, 'cuff', 'box', side * .143, .488, .145, .115, .212, .04, -.12, -side * .18, -side * .36)
      stamp(torso, 'cuff', 'box', side * .135, .219, .154, .114, .07, .027, 0, -side * .2, -side * .15)
      stamp(torso, 'metal', 'box', side * .137, .219, .178, .088, .011, .013, 0, -side * .19, -side * .15)
      stamp(torso, 'seam', 'box', side * .176, .407, -.148, .088, .015, .016, 0, 0, side * .46)
    }
    stamp(torso, 'clothShade', 'gem', 0, .429, -.161, .19, .193, .032)
    stamp(torso, 'signal', 'gem', 0, .429, -.18, .094, .096, .026)
    stamp(torso, 'signal', 'box', .17, .448, .161, .07, .016, .023)

    stamp(head, 'cloth', 'round', 0, .139, -.026, .405, .428, .351)
    stamp(head, 'cuff', 'round', 0, .142, .05, .363, .405, .228)
    stamp(head, 'hair', 'round', 0, .132, .091, .311, .343, .143)
    stamp(head, 'skin', 'round', 0, .157, .118, .251, .211, .112)
    stamp(head, 'visor', 'round', 0, .098, .132, .276, .142, .114)
    stamp(head, 'leather', 'gem', 0, .11, .174, .163, .163, .06)
    stamp(head, 'metal', 'box', 0, .067, .18, .144, .016, .014)
    for (const side of [-1, 1]) {
      stamp(head, 'visor', 'box', side * .057, .193, .15, .100, .039, .028, 0, -side * .27, side * .13)
      stamp(head, 'lens', 'box', side * .056, .192, .17, .088, .014, .016, 0, -side * .24, side * .13)
      stamp(head, side === -1 ? 'seam' : 'signal', 'box', side * .14, .108, .115, .011, .059, .032, 0, -side * .36)
      stamp(head, 'cuff', 'taper', side * .147, -.008, .058, .083, .215, .112, 0, 0, -side * .27)
    }
  }

  function makeLimbs(side: number) {
    const upperArm = new THREE.Group()
    const forearm = new THREE.Group()
    upperArm.position.set(side * .253, .504, 0)
    forearm.position.y = -.252
    torso.add(upperArm)
    upperArm.add(forearm)

    stamp(upperArm, 'cloth', 'round', side * .019, -.052, 0, .194, .222, .226)
    stamp(upperArm, 'cloth', 'taper', side * .026, -.139, 0, .153, .229, .184)
    stamp(upperArm, 'clothShade', 'box', side * .078, -.107, -.023, .044, .121, .134, .03, 0, -side * .09)
    stamp(upperArm, side === -1 ? 'signal' : 'seam', 'box', side * .1, -.09, -.027, .012, .025, .073)
    stamp(forearm, 'clothShade', 'taper', side * .02, -.101, 0, .135, .215, .144)
    stamp(forearm, 'cuff', 'taper', side * .02, -.197, .005, .138, .069, .148)
    stamp(forearm, 'leather', 'round', side * .022, -.256, .015, .114, .147, .117)
    stamp(forearm, 'leather', 'round', -side * .022, -.242, .048, .067, .076, .068)
    if (side === 1) stamp(forearm, 'metal', 'box', .08, -.182, -.014, .029, .062, .082)

    const thigh = new THREE.Group()
    const shin = new THREE.Group()
    const foot = new THREE.Group()
    thigh.position.set(side * .105, 0, 0)
    shin.position.y = -thighLength
    foot.position.y = -shinLength
    hips.add(thigh)
    thigh.add(shin)
    shin.add(foot)

    stamp(thigh, 'pants', 'taper', 0, -.174, 0, .18, .405, .207)
    stamp(thigh, 'knee', 'box', side * .082, -.182, -.03, .040, .177, .109, 0, side * .12)
    stamp(thigh, 'seam', 'box', side * .105, -.169, -.021, .014, .10, .025)
    stamp(shin, 'pants', 'taper', 0, -.155, 0, .141, .38, .156)
    stamp(shin, 'knee', 'round', 0, -.005, .038, .164, .158, .139)
    stamp(shin, 'cuff', 'taper', 0, -.355, 0, .141, .126, .146)
    stamp(foot, 'sole', 'box', 0, -.086, .061, .176, .037, .273)
    stamp(foot, 'leather', 'round', 0, -.053, .056, .172, .102, .266)
    stamp(foot, 'leather', 'round', 0, -.015, -.02, .146, .117, .154)
    stamp(foot, agent ? 'seam' : 'cuff', 'box', side * .068, -.055, .025, .024, .031, .109)
    stamp(foot, side === -1 ? 'signal' : 'metal', 'box', 0, -.049, -.075, .082, .028, .018)
    return { side, upperArm, forearm, thigh, shin, foot }
  }

  const limbs = [makeLimbs(-1), makeLimbs(1)]
  for (const [parent, byMaterial] of stamps) {
    for (const [pigment, parts] of byMaterial) {
      const batch = mergeGeometries(parts)
      parts.forEach(part => part.dispose())
      const mesh = new THREE.Mesh(batch, materials[pigment])
      mesh.castShadow = true
      mesh.receiveShadow = true
      parent.add(mesh)
      batches.push(batch)
    }
  }
  Object.values(geometry).forEach(shape => shape.dispose())
  stamps.clear()

  let previousTime: number | undefined
  let walk = 0
  let phase = 0

  function update(pose: ActorPose) {
    const delta = previousTime === undefined ? 0 : Math.min(.06, Math.max(0, pose.time - previousTime))
    previousTime = pose.time
    walk = THREE.MathUtils.damp(walk, pose.moving ? 1 : 0, 17, delta)
    phase = (phase + delta * 11 * (pose.moving ? 1 : walk)) % (2 * Math.PI)
    group.position.set(pose.x, 0, pose.z)
    group.rotation.y = pose.heading

    const breathing = pose.reduced ? 0 : Math.sin(pose.time * 2.25) * .006
    const bob = pose.reduced ? 0 : (1 - Math.cos(phase * 2)) * .010 * walk
    hips.position.y = hipHeight + breathing + bob
    torso.rotation.x = walk * .08
    torso.rotation.y = pose.reduced ? 0 : Math.sin(phase) * .100 * walk
    torso.rotation.z = pose.reduced ? 0 : -Math.sin(phase) * .052 * walk
    head.rotation.y = pose.reduced ? 0 : -.52 * torso.rotation.y + Math.sin(pose.time * 1.04) * (1 - walk) * .075
    head.rotation.x = -.54 * torso.rotation.x

    for (const limb of limbs) {
      const stride = phase + (limb.side === -1 ? Math.PI : 0)
      const ankleZ = Math.sin(stride) * .257 * walk
      const clearance = Math.max(Math.cos(stride), 0) * (pose.reduced ? .055 : .12) * walk
      const ankleDrop = hips.position.y - footHeight - clearance
      const legReach = Math.min(thighLength + shinLength - .0001, Math.hypot(ankleDrop, ankleZ))
      const front = Math.atan2(ankleZ, ankleDrop)
      const thighAngle = Math.acos(THREE.MathUtils.clamp(
        (thighLength ** 2 + legReach ** 2 - shinLength ** 2) / (2 * thighLength * legReach), -1, 1,
      ))
      const bend = Math.PI - Math.acos(THREE.MathUtils.clamp(
        (thighLength ** 2 + shinLength ** 2 - legReach ** 2) / (2 * thighLength * shinLength), -1, 1,
      ))
      limb.thigh.rotation.x = -front - thighAngle
      limb.shin.rotation.x = bend
      limb.foot.rotation.x = -limb.thigh.rotation.x - bend
      limb.upperArm.rotation.x = Math.sin(stride) * .41 * walk
      limb.upperArm.rotation.z = limb.side * (.095 + walk * .06)
      limb.forearm.rotation.x = -.14 - (.06 + Math.max(-Math.sin(stride), 0) * .37) * walk
    }
  }

  function dispose() {
    group.removeFromParent()
    group.clear()
    batches.forEach(batch => batch.dispose())
    Object.values(materials).forEach(material => material.dispose())
  }

  update({ x: 0, z: 0, heading: 0, moving: false, time: 0, reduced: false })
  return { group, update, dispose }
}
