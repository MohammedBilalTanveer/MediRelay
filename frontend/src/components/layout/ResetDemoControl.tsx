import { useState } from 'react';

import { useAuth } from '../../app/useAuth';
import { useResetDemo } from '../../lib/api/workflow';
import { useDemoActions } from '../../lib/workflow';
import { ConfirmDialog, SuccessMessage } from '../common/ConfirmDialog';
import { ActionButton } from '../common/workflowUi';

export const RESET_CONFIRMATION = 'RESET_DEMO_DATA';

/** Header control: type-to-confirm reset of the synthetic demo dataset. */
export function ResetDemoControl() {
  const [open, setOpen] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const mutation = useResetDemo();
  const demo = useDemoActions();
  const { auth } = useAuth();

  if (!auth?.user.permissions.includes('user.role.assign')) return null;

  return (
    <>
      <ActionButton
        disabledReason={demo.reason}
        onClick={() => {
          setMessage(null);
          setOpen(true);
        }}
      >
        Reset demo data
      </ActionButton>
      {message ? (
        <div className="basis-full">
          <SuccessMessage>{message}</SuccessMessage>
        </div>
      ) : null}
      <ConfirmDialog
        open={open}
        title="Reset demo data"
        description="All synthetic demo data, proposals and audit history are deleted and the deterministic seed is reloaded."
        confirmLabel="Reset demo data"
        typedConfirmation={RESET_CONFIRMATION}
        pending={mutation.isPending}
        error={mutation.error}
        onClose={() => {
          setOpen(false);
          mutation.reset();
        }}
        onConfirm={() =>
          mutation.mutate(undefined, {
            onSuccess: (result) => {
              setOpen(false);
              setMessage(result.message);
            },
          })
        }
      />
    </>
  );
}
