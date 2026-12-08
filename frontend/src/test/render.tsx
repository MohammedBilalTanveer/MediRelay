import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, type RenderResult } from '@testing-library/react';
import type { ReactElement } from 'react';
import { createMemoryRouter, RouterProvider } from 'react-router';

import type { FacilityRef, FacilitySummary, Medicine, MedicineRef } from '../types/api';

/** Renders a route element with a fresh, non-retrying QueryClient (test-only helper). */
export function renderWithProviders(element: ReactElement, path = '/'): RenderResult {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: 0 } },
  });
  const router = createMemoryRouter([{ path, element }], { initialEntries: [path] });
  return render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

/** Builds a JSON `Response` for mocked fetch calls. */
export function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

/** Completes a facility reference with fields required by the facilities-list API response. */
export function asFacilitySummary(facility: FacilityRef): FacilitySummary {
  return {
    ...facility,
    region: 'Northvale (synthetic)',
    priority_tier: 2,
    has_cold_chain_storage: false,
    latitude: 0,
    longitude: 0,
    location_is_synthetic: true,
    risk_counts: null,
  };
}

/** Completes a medicine reference with fields required by the medicines-list API response. */
export function asMedicine(medicine: MedicineRef): Medicine {
  return {
    ...medicine,
    active_ingredient: medicine.name,
    units_per_pack: 10,
    is_active: true,
  };
}
