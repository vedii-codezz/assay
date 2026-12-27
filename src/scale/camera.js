// Shots: where the camera looks, from which side, and how much it takes in. Framing is worked out from the things
// to be shown and the free part of the screen, so every screen size gets the same composition.
import * as THREE from 'three'

const probe = new THREE.PerspectiveCamera(), q = new THREE.Vector3()

/** rect = [x0, x1, y0, y1] in screen pixels. Seen from `dir` at `dist` from the middle of `points`. */
export function fit(points, dir, dist, rect, W, H) {
  const target = new THREE.Box3().setFromPoints(points).getCenter(new THREE.Vector3())
  probe.position.copy(dir).normalize().multiplyScalar(dist).add(target); probe.lookAt(target); probe.updateMatrixWorld()
  let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity
  for (const p of points) {
    probe.worldToLocal(q.copy(p))
    const u = q.x / -q.z, v = q.y / -q.z
    u0 = Math.min(u0, u); u1 = Math.max(u1, u); v0 = Math.min(v0, v); v1 = Math.max(v1, v)
  }
  const [x0, x1, y0, y1] = rect, px = Math.min((x1 - x0) / (u1 - u0), (y1 - y0) / (v1 - v0))   // screen pixels per unit of slope
  const wide = W / px
  return { target, turn: probe.quaternion.clone(), dist, wide: wide * dist,
    ox: ((u0 + u1) / 2 + (W / 2 - (x0 + x1) / 2) / px) / wide, oy: ((v0 + v1) / 2 + ((y0 + y1) / 2 - H / 2) / px) / wide }
}

/** Between two shots: distance and width change by ratio, so a long glide in never balloons on the way. */
export function between(a, b, t, out) {
  const lerp = THREE.MathUtils.lerp
  out.target.lerpVectors(a.target, b.target, t); out.turn.slerpQuaternions(a.turn, b.turn, t)
  out.dist = a.dist * (b.dist / a.dist) ** t; out.wide = a.wide * (b.wide / a.wide) ** t
  out.ox = lerp(a.ox, b.ox, t); out.oy = lerp(a.oy, b.oy, t)
  return out
}
export const blank = () => ({ target: new THREE.Vector3(), turn: new THREE.Quaternion(), dist: 1, wide: 1, ox: 0, oy: 0 })

export function aim(cam, s, W, H) {
  cam.quaternion.copy(s.turn)
  cam.position.set(0, 0, s.dist).applyQuaternion(s.turn).add(s.target)
  const wide = s.wide / s.dist, high = wide * H / W, near = Math.min(.5, s.dist * .1), x = s.ox * wide, y = s.oy * wide
  cam.near = near; cam.far = 40
  cam.projectionMatrix.makePerspective((x - wide / 2) * near, (x + wide / 2) * near, (y + high / 2) * near, (y - high / 2) * near, near, 40)
  cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); cam.updateMatrixWorld()
}
