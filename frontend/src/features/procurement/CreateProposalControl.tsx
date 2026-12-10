import { useState } from 'react';
import { useNavigate } from 'react-router';

import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { fieldClass } from '../../components/common/DataTable';
import { medicineLabel } from '../../components/common/labels';
import { useCreateProposal } from '../../lib/api/workflow';
import { useDemoActions } from '../../lib/workflow';
import type { ProcurementRecommendation } from '../../types/api';
import { primaryButton } from './procurementStyles';

export function CreateProposalControl({ row }: { row: ProcurementRecommendation }) {
  const [open, setOpen] = useState(false);
  const [quantity, setQuantity] = useState(String(row.suggested_order_quantity ?? ''));
  const navigate = useNavigate();
  const demo = useDemoActions();
  const mutation = useCreateProposal();
  const parsed = Number(quantity);
  const valid = Number.isInteger(parsed) && parsed >= 1;
  return (
    <>
      <button
        type="button"
        disabled={Boolean(demo.reason)}
        title={demo.reason ?? undefined}
        className={primaryButton}
        onClick={() => {
          setQuantity(String(row.suggested_order_quantity ?? ''));
          setOpen(true);
        }}
      >
        Create proposal{' '}
        <span className="sr-only">
          {' '}
          for {row.facility.name}, {row.medicine.name}
        </span>
      </button>
      <ConfirmDialog
        open={open}
        title="Create procurement proposal"
        description={`Propose an order of ${medicineLabel(row.medicine)} for ${row.facility.name}. The API stores the recommendation as evidence.`}
        confirmLabel="Create proposal (simulated)"
        reason="optional"
        reasonLabel="Justification"
        extraValid={valid}
        pending={mutation.isPending}
        error={mutation.error}
        onClose={() => {
          setOpen(false);
          mutation.reset();
        }}
        onConfirm={(justification) =>
          mutation.mutate(
            {
              facility_id: row.facility.id,
              medicine_id: row.medicine.id,
              quantity: parsed,
              ...(row.supplier ? { supplier_id: row.supplier.id } : {}),
              ...(justification ? { justification } : {}),
            },
            {
              onSuccess: (created) => {
                setOpen(false);
                void navigate(`/procurement/proposals/${encodeURIComponent(created.id)}`);
              },
            },
          )
        }
      >
        <div className="space-y-3">
          <label className="flex min-w-0 max-w-full flex-col gap-1 text-sm font-medium">
            Quantity ({row.medicine.base_unit})
            <input
              type="number"
              min={1}
              step={1}
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              className={fieldClass}
            />
          </label>
          <p className="text-sm">Supplier: {row.supplier?.name ?? 'None recommended'}</p>
        </div>
      </ConfirmDialog>
    </>
  );
}
