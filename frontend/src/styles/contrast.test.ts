import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import { describe, expect, it } from 'vitest';

/**
 * WCAG 2.2 contrast of the design tokens in index.css. axe reports some contrast checks as
 * "incomplete" (it cannot tell the background behind text), so the palette is checked here
 * directly: 4.5:1 for text (1.4.3) and 3:1 for focus rings and control boundaries (1.4.11).
 */
// Vitest runs from the frontend folder; `css: false` blanks stylesheet imports, so read the file.
const css = readFileSync(resolve(process.cwd(), 'src/styles/index.css'), 'utf8');
const TOKENS = Object.fromEntries(
  [...css.matchAll(/--color-([a-z-]+):\s*(#[0-9a-f]{6})/gi)].map((m) => [m[1], m[2]]),
) as Record<string, string>;

type Rgb = [number, number, number];

function token(name: string): Rgb {
  const hex = TOKENS[name];
  if (hex === undefined) throw new Error(`Unknown colour token: ${name}`);
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255) as Rgb;
}

/** `foreground` at `alpha` over an opaque `background`, as Tailwind's `bg-x/10` renders it. */
function over(foreground: Rgb, background: Rgb, alpha: number): Rgb {
  return foreground.map((value, i) => alpha * value + (1 - alpha) * background[i]!) as Rgb;
}

function luminance(colour: Rgb): number {
  const [r, g, b] = colour.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r! + 0.7152 * g! + 0.0722 * b!;
}

function contrast(a: Rgb, b: Rgb): number {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light! + 0.05) / (dark! + 0.05);
}

const WHITE: Rgb = [1, 1, 1];
const PAGE_BACKGROUNDS = ['canvas', 'surface', 'surface-subtle', 'surface-muted'];
const TEXT_TOKENS = [
  'ink',
  'ink-muted',
  'primary-ink',
  'secondary-ink',
  'critical-ink',
  'warning-ink',
  'success-ink',
  'info',
];

describe('design-token contrast', () => {
  it.each(TEXT_TOKENS.flatMap((text) => PAGE_BACKGROUNDS.map((bg) => [text, bg])))(
    'text %s on %s is at least 4.5:1',
    (text, background) => {
      expect(contrast(token(text), token(background))).toBeGreaterThanOrEqual(4.5);
    },
  );

  it.each([
    ['success-ink', 'success'],
    ['critical-ink', 'critical'],
    ['warning-ink', 'warning'],
    ['info', 'info'],
  ])('status badge text %s on its 10%% %s tint is at least 4.5:1', (text, tone) => {
    // StatusBadge mixes the tint with the surface colour, so this holds on any page background.
    const badge = over(token(tone), token('surface'), 0.1);
    expect(contrast(token(text), badge)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(['sidebar', 'sidebar-active', 'sidebar-hover'])(
    'navigation text on %s is at least 4.5:1',
    (background) => {
      expect(contrast(WHITE, token(background))).toBeGreaterThanOrEqual(4.5);
      expect(
        contrast(over(WHITE, token(background), 0.75), token(background)),
      ).toBeGreaterThanOrEqual(4.5);
    },
  );

  it('section headings in the navigation are at least 4.5:1', () => {
    expect(contrast(token('sidebar-heading'), token('sidebar'))).toBeGreaterThanOrEqual(4.5);
  });

  it.each(PAGE_BACKGROUNDS)(
    'focus ring, control borders and icons on %s are at least 3:1',
    (background) => {
      for (const mark of ['primary', 'control-border', 'muted']) {
        expect(contrast(token(mark), token(background)), mark).toBeGreaterThanOrEqual(3);
      }
    },
  );
});
