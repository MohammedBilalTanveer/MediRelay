import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { StatusBadge, type StatusTone } from './StatusBadge';

const TONES: StatusTone[] = ['success', 'critical', 'warning', 'info', 'neutral'];

describe('StatusBadge', () => {
  it('pairs every tone with a distinct decorative SVG shape and plain-text label', () => {
    const shapes = new Set<string>();
    for (const tone of TONES) {
      const { container, unmount } = render(<StatusBadge tone={tone} label={`${tone} label`} />);
      const badge = screen.getByText(`${tone} label`);
      // The label is the badge's only text: no glyph characters for contrast checks to misread.
      expect(badge.textContent).toBe(`${tone} label`);
      const svg = container.querySelector('svg');
      expect(svg).toHaveAttribute('aria-hidden', 'true');
      shapes.add(svg?.innerHTML ?? '');
      unmount();
    }
    expect(shapes.size).toBe(TONES.length);
  });
});
