/** Whether the live 3D scale may run here. Otherwise the still picture stays. */
let webgl2: boolean | undefined // asking costs a context, so ask once
export const can3d = () =>
  !matchMedia('(prefers-reduced-motion: reduce)').matches &&
  !(navigator as { connection?: { saveData?: boolean } }).connection?.saveData &&
  (webgl2 ??= !!document.createElement('canvas').getContext('webgl2'))
