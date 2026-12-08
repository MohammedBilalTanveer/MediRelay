import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { asFacilitySummary, jsonResponse, renderWithProviders } from '../../test/render';
import type { AssistantChatResponse } from '../../types/api';
import { CopilotPage } from './CopilotPage';

afterEach(() => vi.unstubAllGlobals());

const PROMPTS = ['Give me a network summary.', 'What should we procure first?'];
const ANSWER: AssistantChatResponse = {
  mode: 'fallback',
  provider_status: 'not_configured',
  answer: 'As of 7 Dec 2026, 3 pairs are at critical stockout risk.',
  intent: 'network_summary',
  tool_calls: [
    {
      tool: 'get_network_summary',
      input: {},
      output_summary: '3 critical pairs across 12 facilities',
    },
  ],
  evidence: [
    {
      label: 'Pairs at critical stockout risk',
      value: 3,
      entity_type: 'network',
      entity_id: null,
      as_of: '2026-12-07',
    },
    {
      label: 'Northvale Regional Hospital',
      value: 'critical',
      entity_type: 'facility',
      entity_id: 'f-1',
      as_of: '2026-12-07',
    },
  ],
  links: [{ label: 'Overview', path: '/overview' }],
  suggested_prompts: PROMPTS,
  warnings: [{ code: 'SYNTHETIC_DATA', message: 'All figures come from synthetic demo data.' }],
};

type Handler = (init?: RequestInit) => Response;

function stub(chat: Handler) {
  const fetchMock = vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input);
    if (url.startsWith('/api/v1/assistant/status'))
      return Promise.resolve(
        jsonResponse({ provider_status: 'not_configured', suggested_prompts: PROMPTS }),
      );
    if (url.startsWith('/api/v1/assistant/chat')) return Promise.resolve(chat(init));
    if (url.startsWith('/api/v1/facilities'))
      return Promise.resolve(
        jsonResponse({
          items: [
            asFacilitySummary({
              id: 'f-1',
              code: 'NV-RH01',
              name: 'Northvale Regional Hospital',
              facility_type: 'regional_hospital',
              status: 'active',
            }),
          ],
          total: 1,
          page: 1,
          page_size: 100,
        }),
      );
    if (url.startsWith('/api/v1/medicines'))
      return Promise.resolve(jsonResponse({ items: [], total: 0, page: 1, page_size: 100 }));
    return Promise.resolve(
      jsonResponse({ error: { code: 'NOT_FOUND', message: 'nf', details: {} } }, 404),
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

describe('CopilotPage', () => {
  it('labels rule-based mode honestly and offers suggested prompts', async () => {
    stub(() => jsonResponse(ANSWER));
    renderWithProviders(<CopilotPage />, '/copilot');
    expect(
      await screen.findByText('Rule-based mode (no AI provider configured)'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: PROMPTS[0] })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
  });

  it('sends the question with the selected context and shows evidence and links', async () => {
    let body: unknown = null;
    stub((init) => {
      body = JSON.parse(String(init?.body));
      return jsonResponse(ANSWER);
    });
    renderWithProviders(<CopilotPage />, '/copilot');
    await screen.findByRole('option', { name: /Northvale Regional Hospital/ });
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Facility' }), 'f-1');
    await userEvent.type(
      screen.getByRole('textbox', { name: 'Ask the Copilot' }),
      'Why is this facility at risk?{Enter}',
    );

    expect(await screen.findByText(ANSWER.answer)).toBeInTheDocument();
    expect(body).toEqual({
      message: 'Why is this facility at risk?',
      context: { facility_id: 'f-1', medicine_id: null },
    });
    expect(screen.getByText('Rule-based answer · no AI model used')).toBeInTheDocument();
    const evidence = screen.getByRole('table', { name: /Supporting values/ });
    expect(within(evidence).getByText('3')).toBeInTheDocument();
    expect(
      within(evidence).getByRole('link', { name: 'Northvale Regional Hospital' }),
    ).toHaveAttribute('href', '/facilities/f-1');
    expect(screen.getByRole('navigation', { name: 'Open related pages' })).toHaveTextContent(
      'Overview',
    );
    expect(screen.getByText('All figures come from synthetic demo data.')).toBeInTheDocument();
    expect(screen.getByRole('textbox', { name: 'Ask the Copilot' })).toHaveValue('');
  });

  it('shows a rate-limit error with retry, and retry recovers', async () => {
    let calls = 0;
    stub(() => {
      calls += 1;
      return calls === 1
        ? jsonResponse({ error: { code: 'RATE_LIMITED', message: 'Too many', details: {} } }, 429)
        : jsonResponse(ANSWER);
    });
    renderWithProviders(<CopilotPage />, '/copilot');
    await userEvent.click(await screen.findByRole('button', { name: PROMPTS[0] }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent(/Too many questions/);
    await userEvent.click(within(alert).getByRole('button', { name: 'Retry' }));
    expect(await screen.findByText(ANSWER.answer)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByRole('alert')).toBeNull());
    expect(calls).toBe(2);
  });

  it('blocks messages over the length limit', async () => {
    const fetchMock = stub(() => jsonResponse(ANSWER));
    renderWithProviders(<CopilotPage />, '/copilot');
    const input = await screen.findByRole('textbox', { name: 'Ask the Copilot' });
    await userEvent.click(input);
    await userEvent.paste('x'.repeat(1001));
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes('/assistant/chat'))).toBe(false);
  });
});
