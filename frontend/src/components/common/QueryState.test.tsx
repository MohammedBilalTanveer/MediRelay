import type { UseQueryResult } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

import { ApiError } from '../../lib/api/client';
import { EmptyState, QueryContent } from './QueryState';

type Rows = { items: string[] };

function queryState(state: Partial<UseQueryResult<Rows>>): UseQueryResult<Rows> {
  return {
    isPending: false,
    isError: false,
    error: null,
    data: undefined,
    refetch: vi.fn(),
    ...state,
  } as UseQueryResult<Rows>;
}

function renderContent(query: UseQueryResult<Rows>, insetError = false) {
  return render(
    <QueryContent
      query={query}
      loadingLabel="Loading rows…"
      insetError={insetError}
      isEmpty={(data) => data.items.length === 0}
      empty={<EmptyState title="No rows." />}
    >
      {(data) => (
        <ul>
          {data.items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      )}
    </QueryContent>,
  );
}

describe('QueryContent', () => {
  it('shows the labelled loading state while the query is pending', () => {
    renderContent(queryState({ isPending: true }));
    expect(screen.getByText('Loading rows…')).toBeInTheDocument();
    expect(screen.queryByRole('list')).toBeNull();
  });

  it('shows the error with a retry that refetches', () => {
    const refetch = vi.fn();
    const { container } = renderContent(
      queryState({ isError: true, error: new ApiError(500, 'X', 'Server failed.'), refetch }),
      true,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Server failed.');
    expect(container.querySelector('.p-4 [role="alert"]')).not.toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }));
    expect(refetch).toHaveBeenCalledOnce();
  });

  it('shows the empty state only when the data is empty', () => {
    renderContent(queryState({ data: { items: [] } }));
    expect(screen.getByText('No rows.')).toBeInTheDocument();
    expect(screen.queryByRole('list')).toBeNull();
  });

  it('renders the content with the loaded data', () => {
    renderContent(queryState({ data: { items: ['alpha', 'beta'] } }));
    expect(screen.getAllByRole('listitem').map((item) => item.textContent)).toEqual([
      'alpha',
      'beta',
    ]);
  });
});
