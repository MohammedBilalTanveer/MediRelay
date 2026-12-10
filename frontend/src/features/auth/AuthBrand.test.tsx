import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { BrandMark, BrandPanel } from './AuthBrand';

describe('BrandMark', () => {
  it('uses light secondary text on the dark brand panel', () => {
    render(<BrandMark onDark />);
    // text-ink-muted is about 2.7:1 on the navy panel; slate-300 is above 9:1.
    expect(screen.getByText('Sentinel')).toHaveClass('text-slate-300');
    expect(screen.getByText('Sentinel')).not.toHaveClass('text-ink-muted');
  });

  it('keeps the muted ink on light surfaces', () => {
    render(<BrandMark compact />);
    expect(screen.getByText('Sentinel')).toHaveClass('text-ink-muted');
  });

  it('places the panel text on a solid background so contrast is measurable', () => {
    const { container } = render(<BrandPanel />);
    const panel = container.querySelector('aside');
    expect(panel).toHaveClass('bg-sidebar');
    expect(panel?.getAttribute('style') ?? '').not.toMatch(/gradient/);
    expect(container.innerHTML).not.toMatch(/gradient/);
  });
});
