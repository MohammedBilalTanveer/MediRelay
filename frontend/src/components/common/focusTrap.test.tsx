import { fireEvent, render, screen } from '@testing-library/react';
import { useRef } from 'react';
import { describe, expect, it } from 'vitest';

import { trapTabKey } from './focusTrap';

function Trap({ empty = false }: { empty?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  return (
    <div ref={ref} tabIndex={-1} data-testid="trap" onKeyDown={(e) => trapTabKey(e, ref.current)}>
      {empty ? null : (
        <>
          <button type="button">First</button>
          <button type="button" disabled>
            Disabled
          </button>
          <a href="#x">Last</a>
        </>
      )}
    </div>
  );
}

describe('trapTabKey', () => {
  it('wraps Tab from the last focusable element to the first', () => {
    render(<Trap />);
    const last = screen.getByRole('link', { name: 'Last' });
    last.focus();
    fireEvent.keyDown(last, { key: 'Tab' });
    expect(screen.getByRole('button', { name: 'First' })).toHaveFocus();
  });

  it('wraps Shift+Tab from the first element or the container to the last', () => {
    render(<Trap />);
    const first = screen.getByRole('button', { name: 'First' });
    first.focus();
    fireEvent.keyDown(first, { key: 'Tab', shiftKey: true });
    expect(screen.getByRole('link', { name: 'Last' })).toHaveFocus();

    const container = screen.getByTestId('trap');
    container.focus();
    fireEvent.keyDown(container, { key: 'Tab', shiftKey: true });
    expect(screen.getByRole('link', { name: 'Last' })).toHaveFocus();
  });

  it('keeps focus in place when nothing inside can receive it', () => {
    render(<Trap empty />);
    const container = screen.getByTestId('trap');
    container.focus();
    const allowed = fireEvent.keyDown(container, { key: 'Tab' });
    expect(allowed).toBe(false);
    expect(container).toHaveFocus();
  });
});
