import { render, screen } from '@testing-library/react';
import { createMemoryRouter, RouterProvider } from 'react-router';
import { describe, expect, it, vi } from 'vitest';

import { routes } from './router';
import { RouteErrorPage } from './RouteErrorPage';

function Boom(): never {
  throw new Error('render failed');
}

describe('RouteErrorPage', () => {
  it('shows a recoverable message with the error detail and a way back', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {});
    const router = createMemoryRouter(
      [{ path: '/', element: <Boom />, errorElement: <RouteErrorPage /> }],
      { initialEntries: ['/'] },
    );
    render(<RouterProvider router={router} />);
    expect(
      await screen.findByRole('heading', { level: 1, name: 'This page could not be displayed' }),
    ).toBeInTheDocument();
    expect(screen.getByText('Details: render failed')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to Overview' })).toHaveAttribute(
      'href',
      '/overview',
    );
    expect(screen.getByRole('button', { name: 'Reload page' })).toBeInTheDocument();
  });

  it('is mounted inside the app shell for every page route', () => {
    const shell = routes.find((route) => route.path === '/');
    expect(shell?.path).toBe('/');
    expect(shell?.children).toHaveLength(1);
    const layout = shell?.children?.[0];
    expect(layout?.errorElement).toBeTruthy();
    expect(layout?.children?.length).toBeGreaterThan(20);
  });
});
