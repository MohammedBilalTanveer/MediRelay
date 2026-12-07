import { useState, type ReactNode } from 'react';

import { ConfirmDialog, SuccessMessage } from './ConfirmDialog';
import { ActionButton } from './workflowUi';

export interface ActionDef {
  key: string;
  label: string;
  variant?: 'primary' | 'secondary' | 'danger';
  title: string;
  description: string;
  confirmLabel: string;
  reason?: 'required' | 'optional' | false;
  successMessage: string;
}

interface ActionPanelProps {
  actions: ActionDef[];
  /** Runs the API call; must reject on non-2xx so no success is ever shown. */
  perform: (key: string, reason: string | undefined) => Promise<unknown>;
  pending: boolean;
  error: unknown;
  resetError: () => void;
  enabled: boolean;
  disabledReason: string | null;
  /** Extra form fields for a given action (parent owns the state). */
  extra?: (key: string) => { node: ReactNode; valid: boolean } | null;
  emptyText: string;
}

/** Buttons for the valid transitions plus the confirmation dialog and success message. */
export function ActionPanel({
  actions,
  perform,
  pending,
  error,
  resetError,
  enabled,
  disabledReason,
  extra,
  emptyText,
}: ActionPanelProps) {
  const [active, setActive] = useState<ActionDef | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function close() {
    setActive(null);
    resetError();
  }

  const extraForActive = active && extra ? extra(active.key) : null;

  return (
    <div className="space-y-3 p-4">
      {notice ? <SuccessMessage>{notice}</SuccessMessage> : null}
      {actions.length === 0 ? (
        <p className="text-sm text-ink-muted">{emptyText}</p>
      ) : (
        <>
          <div className="flex flex-wrap gap-2">
            {actions.map((def) => (
              <ActionButton
                key={def.key}
                variant={def.variant}
                disabledReason={enabled ? null : disabledReason}
                onClick={() => {
                  setNotice(null);
                  resetError();
                  setActive(def);
                }}
              >
                {def.label}
              </ActionButton>
            ))}
          </div>
          <p className="text-xs text-ink-muted">
            {enabled
              ? 'Simulated actions: no real shipment, purchase or authorisation occurs.'
              : disabledReason}
          </p>
        </>
      )}
      {active ? (
        <ConfirmDialog
          open
          title={active.title}
          description={active.description}
          confirmLabel={active.confirmLabel}
          reason={active.reason ?? false}
          pending={pending}
          error={error}
          extraValid={extraForActive?.valid ?? true}
          onClose={close}
          onConfirm={(reason) => {
            void perform(active.key, reason).then(
              () => {
                setNotice(active.successMessage);
                setActive(null);
              },
              () => undefined, // surfaced through `error`; no success message
            );
          }}
        >
          {extraForActive?.node}
        </ConfirmDialog>
      ) : null}
    </div>
  );
}
