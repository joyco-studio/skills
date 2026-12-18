// Run in the host project. Use a self-contained, geometry-decoded GLB.
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

const [file, sheet, filter, start = '0', end = 'Infinity'] = process.argv.slice(2)
const [width, height] = (sheet ?? '').split('x').map(Number)
const first = Number(start)
const last = Number(end)
if (
  !file ||
  !/^\d+x\d+$/.test(sheet) ||
  !width ||
  !height ||
  !Number.isInteger(first) ||
  first < 0 ||
  !(last === Infinity || Number.isInteger(last)) ||
  last <= first
) {
  throw new Error('Usage: node glb-metrics.mjs model.glb WxH [meshName [firstTriangle endExclusive]]')
}

const bytes = await readFile(file)
if (
  bytes.toString('ascii', 0, 4) !== 'glTF' ||
  bytes.readUInt32LE(4) !== 2 ||
  bytes.readUInt32LE(8) !== bytes.length ||
  bytes.toString('ascii', 16, 20) !== 'JSON'
) {
  throw new Error('Expected a complete GLB 2.0 file')
}
const offset = bytes.readUInt32LE(12) + 20
const gltf = JSON.parse(bytes.toString('utf8', 20, offset))
if (gltf.buffers?.length !== 1 || gltf.buffers[0].uri || bytes.toString('ascii', offset + 4, offset + 8) !== 'BIN\0') {
  throw new Error('Expected one embedded geometry buffer')
}
if (gltf.extensionsUsed?.some((key) => /draco|meshopt/i.test(key))) {
  throw new Error('Decode geometry first. Compressed accessors cannot establish UV density.')
}

// Let the installed loader handle stride, normalization, skins and node transforms.
// Exclude image loading and use the default pose, retaining raw primitive identities.
const require = createRequire(resolve('package.json'))
const { GLTFLoader } = await import(pathToFileURL(require.resolve('three/addons/loaders/GLTFLoader.js')))
const materials = gltf.materials ?? []
const imageViews = new Set((gltf.images ?? []).map((image) => image.bufferView))
gltf.materials = materials.map(({ name }) => ({ name }))
delete gltf.textures
delete gltf.images
const json = Buffer.from(JSON.stringify(gltf))
const padded = Buffer.alloc(Math.ceil(json.length / 4) * 4, 32)
json.copy(padded)
const stripped = Buffer.concat([bytes.subarray(0, 20), padded, bytes.subarray(offset)])
stripped.writeUInt32LE(stripped.length, 8)
stripped.writeUInt32LE(padded.length, 12)
const { scene, parser } = await new GLTFLoader().parseAsync(
  stripped.buffer.slice(stripped.byteOffset, stripped.byteOffset + stripped.length),
  ''
)
scene.updateMatrixWorld(true)
const rows = []
scene.traverse((mesh) => {
  if (!mesh.isMesh) return
  const ref = parser.associations.get(mesh)
  const source = gltf.meshes[ref?.meshes]
  if (filter && filter !== source?.name && filter !== mesh.name) return
  if (mesh.isInstancedMesh) throw new Error('Expand GPU instances before measuring ' + mesh.name)
  const primitive = source?.primitives[ref.primitives]
  if (!primitive || (primitive.mode ?? 4) !== 4)
    throw new Error('Expected indexed or unindexed triangles: ' + mesh.name)
  const { attributes, index } = mesh.geometry
  const count = (index?.count ?? attributes.position.count) / 3
  if (first >= count || (last !== Infinity && last > count)) throw new Error('Triangle range exceeds ' + mesh.name)
  const stop = Math.min(last, count)
  const uvSets = Object.keys(attributes).filter((k) => /^uv\d*$/.test(k))
  const uv = Object.fromEntries(uvSets.map((k) => [k, { texelArea: 0, collapsed: 0 }]))
  const pos = Array.from({ length: 3 }, () => mesh.position.clone())
  let area = 0,
    collapsed = 0
  for (let t = first; t < stop; t++) {
    const ids = [0, 1, 2].map((i) => (index ? index.getX(3 * t + i) : 3 * t + i))
    ids.forEach((id, i) => mesh.getVertexPosition(id, pos[i]).applyMatrix4(mesh.matrixWorld))
    const triangle = pos[1].sub(pos[0]).cross(pos[2].sub(pos[0])).length() / 2
    if (!Number.isFinite(triangle)) throw new Error('Invalid positions: ' + mesh.name)
    if (!triangle) {
      collapsed++
      continue
    }
    area += triangle
    for (const key of uvSets) {
      const attribute = attributes[key]
      const [a, b, c] = ids
      const u = attribute.getX(a),
        v = attribute.getY(a)
      const det = (attribute.getX(b) - u) * (attribute.getY(c) - v) - (attribute.getY(b) - v) * (attribute.getX(c) - u)
      const pixels = (Math.abs(det) * width * height) / 2
      if (!Number.isFinite(pixels)) throw new Error('Invalid UVs: ' + mesh.name)
      uv[key].texelArea += pixels
      if (!pixels) uv[key].collapsed++
    }
  }
  for (const metric of Object.values(uv)) metric.texelsPerUnit = area ? Math.sqrt(metric.texelArea / area) : null
  rows.push({
    object: mesh.name,
    mesh: source.name,
    primitive: ref.primitives,
    material: materials[primitive.material]?.name,
    triangles: stop - first,
    collapsed,
    area,
    tangents: !!attributes.tangent,
    skinned: !!mesh.isSkinnedMesh,
    uv,
  })
})
if (!rows.length) throw new Error('No matching meshes in the default scene')
console.log(
  JSON.stringify(
    {
      file,
      bytes: bytes.length,
      sheet,
      embeddedImageBytes: [...imageViews].reduce((sum, id) => sum + (gltf.bufferViews?.[id]?.byteLength ?? 0), 0),
      rows,
    },
    null,
    2
  )
)
