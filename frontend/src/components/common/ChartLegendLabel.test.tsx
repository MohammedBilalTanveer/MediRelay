import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { ChartLegendLabel } from './ChartLegendLabel';

describe('ChartLegendLabel', () => {
  it('renders legend text in the body ink, not the series colour', () => {
    render(<ChartLegendLabel value="Projected stock" />);
    expect(screen.getByText('Projected stock')).toHaveClass('text-ink');
  });
});
