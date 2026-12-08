/** True when the user asked the OS/browser to minimise motion; charts then skip animation. */
export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return true;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/** Chart palette from the design tokens. Colour is never the only signal (see ChartPanel). */
export const CHART_COLORS = {
  primary: '#397b96',
  secondary: '#548c88',
  critical: '#b95757',
  warning: '#b9823d',
  healthy: '#54816b',
  muted: '#687984',
  grid: '#e3e9ed',
  ink: '#4c5e6a', // axis and data-label text: readable but quieter than headings
} as const;

export const CHART_INITIAL_SIZE = { width: 640, height: 256 } as const;
