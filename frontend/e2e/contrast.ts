import type { Page } from '@playwright/test';

/**
 * Resolves axe `incomplete` colour-contrast results by computing the ratio directly.
 *
 * axe leaves a contrast check undecided for reasons that do not change the colours themselves:
 * text partly scrolled out of a scroll container (`elmPartiallyObscured`), very short text such
 * as a single digit (`shortTextContent`) and text drawn inside or over graphics (`imgNode`). For
 * those reasons this helper measures the text colour against the backgrounds actually behind it:
 * - HTML text: the composited background colours of the element and its ancestors;
 * - SVG chart text: that background and every filled shape the label's box overlaps;
 * - text over a canvas or image: the worst case of the label's own backgrounds over black and
 *   over white, since the pixels behind it are not known.
 * Any other undecided result (gradients, background images, overlapping elements, other rules)
 * stays unresolved and fails the scan, so it has to be fixed in the markup instead.
 */
export const COMPUTABLE_REASONS = ['elmPartiallyObscured', 'shortTextContent', 'imgNode'] as const;

export interface IncompleteResult {
  id: string;
  nodes: { target: unknown[]; any: { data?: unknown }[] }[];
}

export interface ContrastMeasurement {
  target: string;
  reason: string;
  ratio: number;
  required: number;
  error?: string;
}

function messageKey(node: IncompleteResult['nodes'][number]): string | undefined {
  const data = node.any[0]?.data;
  if (data && typeof data === 'object' && 'messageKey' in data) {
    return String((data as { messageKey: unknown }).messageKey);
  }
  return undefined;
}

/** Runs in the browser: measures each target's contrast ratio and required minimum. */
function measureInPage(items: { target: string; reason: string }[]): ContrastMeasurement[] {
  type Rgba = [number, number, number, number];
  type Rgb = [number, number, number];
  const canvas = document.createElement('canvas');
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext('2d', { willReadFrequently: true });
  if (!ctx) throw new Error('2D canvas unavailable');

  // Let the browser convert any CSS colour syntax (oklch, color-mix, …) to sRGB.
  const parse = (css: string): Rgba => {
    ctx.clearRect(0, 0, 1, 1);
    ctx.fillStyle = 'rgba(0, 0, 0, 0)';
    ctx.fillStyle = css;
    ctx.fillRect(0, 0, 1, 1);
    const d = ctx.getImageData(0, 0, 1, 1).data;
    return [d[0] ?? 0, d[1] ?? 0, d[2] ?? 0, (d[3] ?? 0) / 255];
  };
  const over = (top: Rgba, bottom: Rgb): Rgb => [
    top[0] * top[3] + bottom[0] * (1 - top[3]),
    top[1] * top[3] + bottom[1] * (1 - top[3]),
    top[2] * top[3] + bottom[2] * (1 - top[3]),
  ];
  const luminance = (c: Rgb): number => {
    const [r, g, b] = c.map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    }) as Rgb;
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const contrast = (a: Rgb, b: Rgb): number => {
    const x = luminance(a);
    const y = luminance(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  };
  const opacityOf = (el: Element): number => {
    let value = 1;
    for (let n: Element | null = el; n; n = n.parentElement) {
      value *= Number(getComputedStyle(n).opacity);
    }
    return value;
  };
  /** Background layers from `start` upwards until one is opaque; null if an image is involved. */
  const ancestorLayers = (start: Element): Rgba[] | null => {
    const layers: Rgba[] = [];
    for (let n: Element | null = start; n; n = n.parentElement) {
      const style = getComputedStyle(n);
      if (style.backgroundImage !== 'none') return null;
      const colour = parse(style.backgroundColor);
      if (colour[3] > 0) layers.push(colour);
      if (colour[3] >= 1) return layers;
    }
    return [...layers, [255, 255, 255, 1]];
  };
  const flatten = (layers: Rgba[], backdrop: Rgb): Rgb =>
    layers.reduceRight<Rgb>((below, layer) => over(layer, below), backdrop);
  const intersects = (a: DOMRect, b: DOMRect): boolean =>
    a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

  const WHITE: Rgb = [255, 255, 255];
  const BLACK: Rgb = [0, 0, 0];

  /** Adds one element's background to `layers`; true once the stack below is hidden. */
  const addLayer = (n: Element, layers: Rgba[]): boolean | 'image' => {
    const style = getComputedStyle(n);
    if (style.backgroundImage !== 'none') return 'image';
    const colour = parse(style.backgroundColor);
    if (colour[3] > 0) layers.push(colour);
    return colour[3] >= 1;
  };

  /** What an SVG draws inside `box`: its background plus every filled shape overlapping it. */
  const svgBackdrops = (svg: SVGSVGElement, box: DOMRect): Rgb[] | null => {
    const base = ancestorLayers(svg);
    if (!base) return null;
    const surface = flatten(base, WHITE);
    const fills = [...svg.querySelectorAll('rect, path, circle, ellipse, polygon')]
      .filter(
        (s) => !s.closest('defs, clipPath, mask') && intersects(s.getBoundingClientRect(), box),
      )
      .flatMap((shape) => {
        const style = getComputedStyle(shape);
        const fill = parse(style.fill);
        const alpha = fill[3] * Number(style.fillOpacity) * opacityOf(shape);
        return alpha > 0 ? [over([fill[0], fill[1], fill[2], alpha], surface)] : [];
      });
    return [surface, ...fills];
  };

  /**
   * `pointer-events: none` hides an element from elementsFromPoint: take its own layers from its
   * ancestors until one is in the stack. Returns the result when one of those layers is opaque.
   */
  const ownLayers = (el: Element, stack: Element[], layers: Rgba[]): Rgb[] | string | null => {
    for (let n: Element | null = el; n && !stack.includes(n); n = n.parentElement) {
      const hidden = addLayer(n, layers);
      if (hidden === 'image') return 'background image behind text';
      if (hidden) return [flatten(layers, WHITE)];
    }
    return null;
  };

  /** Backdrops when `n` is a graphic (inline SVG, canvas, image or video), else null. */
  const graphicBackdrops = (
    n: Element,
    el: Element,
    box: DOMRect,
    layers: Rgba[],
  ): Rgb[] | string | null => {
    if (n instanceof SVGSVGElement && !n.contains(el)) {
      const svg = svgBackdrops(n, box);
      return svg ? svg.map((bg) => flatten(layers, bg)) : 'SVG without a measurable background';
    }
    // Pixels of a canvas, image or video are unknown: use the worst of black and white.
    if (['IMG', 'CANVAS', 'VIDEO'].includes(n.tagName)) {
      return [flatten(layers, BLACK), flatten(layers, WHITE)];
    }
    return null;
  };

  /** HTML text drawn over graphics: walk what is painted at the text's centre, top down. */
  const pointBackdrops = (el: Element): Rgb[] | string => {
    el.scrollIntoView({ block: 'center', inline: 'center' });
    const box = el.getBoundingClientRect();
    const stack = document.elementsFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    const layers: Rgba[] = [];
    const start = stack.findIndex((n) => n === el || el.contains(n));
    if (start < 0) {
      const own = ownLayers(el, stack, layers);
      if (own) return own;
    }
    for (const n of stack.slice(Math.max(start, 0))) {
      const graphic = graphicBackdrops(n, el, box, layers);
      if (graphic) return graphic;
      const hidden = addLayer(n, layers);
      if (hidden === 'image') return 'background image behind text';
      if (hidden) break;
    }
    return [flatten(layers, WHITE)];
  };

  /** Every backdrop the text can sit on. */
  const backdrops = (el: Element, reason: string): Rgb[] | string => {
    if (el instanceof SVGElement) {
      const svg = el.closest('svg');
      const found = svg ? svgBackdrops(svg, el.getBoundingClientRect()) : null;
      return found ?? 'SVG text without a measurable background';
    }
    if (reason === 'imgNode') return pointBackdrops(el);
    const layers = ancestorLayers(el);
    return layers ? [flatten(layers, WHITE)] : 'background image behind text';
  };

  return items.map(({ target, reason }) => {
    const el = document.querySelector(target);
    if (!el) return { target, reason, ratio: 0, required: 0, error: 'element not found' };
    const style = getComputedStyle(el);
    const size = Number.parseFloat(style.fontSize);
    const bold = Number.parseInt(style.fontWeight, 10) >= 700;
    const required = size >= 24 || (bold && size >= 18.66) ? 3 : 4.5;
    const text = parse(el instanceof SVGElement ? style.fill : style.color);
    if (text[3] === 0) return { target, reason, ratio: 0, required, error: 'no text colour' };
    const fg: Rgba = [text[0], text[1], text[2], text[3] * opacityOf(el)];
    const found = backdrops(el, reason);
    if (typeof found === 'string') return { target, reason, ratio: 0, required, error: found };
    const ratio = Math.min(...found.map((bg) => contrast(over(fg, bg), bg)));
    return { target, reason, ratio: Math.round(ratio * 100) / 100, required };
  });
}

/**
 * Splits axe `incomplete` results into measured contrast checks and items that stay unresolved.
 * Callers fail on any unresolved item and on any measurement below its required ratio.
 */
export async function resolveIncomplete(
  page: Page,
  incomplete: IncompleteResult[],
): Promise<{ measured: ContrastMeasurement[]; unresolved: string[] }> {
  const unresolved: string[] = [];
  const items: { target: string; reason: string }[] = [];
  for (const result of incomplete) {
    for (const node of result.nodes) {
      const target = node.target.map(String).join(' ');
      const reason = messageKey(node) ?? 'unknown';
      const computable = (COMPUTABLE_REASONS as readonly string[]).includes(reason);
      if (result.id === 'color-contrast' && computable && node.target.length === 1) {
        items.push({ target, reason });
      } else {
        unresolved.push(`${result.id} (${reason}): ${target}`);
      }
    }
  }
  const measured = items.length > 0 ? await page.evaluate(measureInPage, items) : [];
  for (const m of measured) {
    if (m.error) unresolved.push(`color-contrast (${m.reason}): ${m.target} — ${m.error}`);
  }
  return { measured: measured.filter((m) => !m.error), unresolved };
}
