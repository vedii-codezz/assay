/** Whether the live 3D scale may run here. Otherwise the still picture stays. */
export const can3d = () =>
  !matchMedia('(prefers-reduced-motion: reduce)').matches &&
  !(navigator as { connection?: { saveData?: boolean } }).connection?.saveData &&
  !!document.createElement('canvas').getContext('webgl2')
