import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import Modal from '../components/Modal.jsx';
import { PageHeader } from '../components/FormField.jsx';

const STATUS_STYLES = {
  pending: 'bg-sky-50 text-sky-700',
  confirmed: 'bg-amber-50 text-amber-700',
  ready: 'bg-violet-50 text-violet-700',
  completed: 'bg-emerald-50 text-emerald-700',
  held: 'bg-sky-50 text-sky-700',
  collected: 'bg-emerald-50 text-emerald-700',
  expired: 'bg-slate-100 text-slate-500',
  cancelled: 'bg-rose-50 text-rose-700',
};

// Mirrors the backend transition map — buttons only offer legal moves.
const NEXT_ACTIONS = {
  otc:         { pending: ['confirmed', 'cancelled'], confirmed: ['ready', 'cancelled'], ready: ['completed', 'cancelled'] },
  rx:          { pending: ['confirmed', 'cancelled'], confirmed: ['ready', 'cancelled'], ready: ['completed', 'cancelled'] },
  reservation: { held: ['collected', 'expired', 'cancelled'] },
};

const TYPE_LABELS = { otc: 'OTC order', rx: 'Rx order', reservation: 'Reservation' };

function StatusBadge({ status }) {
  return (
    <span className={`inline-block text-xs font-medium rounded-lg px-2 py-1 ${STATUS_STYLES[status] || ''}`}>
      {status}
    </span>
  );
}

export default function Orders() {
  const qc = useQueryClient();
  const { user, activeBranchId } = useAuth();
  const branchParam = user?.role === 'admin' ? activeBranchId : '';
  const [statusFilter, setStatusFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [viewing, setViewing] = useState(null);

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['orders', statusFilter, typeFilter, branchParam],
    queryFn: async () => (await api.get('/orders', {
      params: {
        ...(statusFilter ? { status: statusFilter } : {}),
        ...(typeFilter ? { order_type: typeFilter } : {}),
        ...(branchParam ? { branch_id: branchParam } : {}),
      },
    })).data,
  });

  const move = useMutation({
    mutationFn: async ({ id, status }) => (await api.patch(`/orders/${id}`, { status })).data,
    onSuccess: (updated) => {
      toast.success(`Order ${updated.reference} → ${updated.status}`);
      qc.invalidateQueries({ queryKey: ['orders'] });
      setViewing(updated);
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  return (
    <div>
      <PageHeader
        title="Orders & reservations"
        description="Chat-placed OTC orders, pharmacist-approved Rx orders, and reserve-and-collect holds. Completing an order deducts stock (earliest expiry first) and writes the audit log."
        actions={
          <>
            <select className="input w-36" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
              <option value="">All types</option>
              <option value="otc">OTC</option>
              <option value="rx">Rx</option>
              <option value="reservation">Reservation</option>
            </select>
            <select className="input w-36" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="">All statuses</option>
              {Object.keys(STATUS_STYLES).map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['reference', 'customer_name', 'customer_phone', 'branch_name']}
        searchPlaceholder="Search orders…"
        columns={[
          { key: 'reference', header: 'Ref', width: '100px', render: (r) => (
            <span className="font-mono text-xs font-medium text-slate-700">{r.reference}</span>
          ) },
          { key: 'order_type', header: 'Type', width: '110px', render: (r) => TYPE_LABELS[r.order_type] || r.order_type },
          { key: 'customer_name', header: 'Customer', render: (r) => (
            <div>
              <div className="font-medium text-slate-800">{r.customer_name || '—'}</div>
              <div className="text-xs text-slate-500">{r.customer_phone}</div>
            </div>
          ) },
          { key: 'branch_name', header: 'Branch' },
          { key: 'total', header: 'Total (Rs.)', width: '100px', render: (r) => r.total?.toLocaleString() },
          { key: 'status', header: 'Status', width: '110px', render: (r) => <StatusBadge status={r.status} /> },
          { key: 'created_at', header: 'Placed', width: '110px', render: (r) => (
            r.created_at ? new Date(r.created_at).toLocaleString() : '—'
          ) },
          { key: '_actions', header: '', width: '90px', render: (r) => (
            <button className="btn-secondary text-xs" onClick={() => setViewing(r)}>Open</button>
          ) },
        ]}
      />

      <Modal
        open={!!viewing}
        onClose={() => setViewing(null)}
        title={viewing ? `${viewing.reference} — ${TYPE_LABELS[viewing.order_type]}` : ''}
        maxWidth="max-w-xl"
        footer={
          viewing && (
            <>
              <button className="btn-secondary" onClick={() => setViewing(null)}>Close</button>
              {(NEXT_ACTIONS[viewing.order_type]?.[viewing.status] || []).map((next) => (
                <button
                  key={next}
                  className={next === 'cancelled' || next === 'expired' ? 'btn-secondary text-rose-600' : 'btn-primary'}
                  disabled={move.isPending}
                  onClick={() => move.mutate({ id: viewing.id, status: next })}
                >
                  Mark {next}
                </button>
              ))}
            </>
          )
        }
      >
        {viewing && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3">
              <div><span className="text-slate-400">Customer:</span> {viewing.customer_name || '—'} ({viewing.customer_phone})</div>
              <div><span className="text-slate-400">Branch:</span> {viewing.branch_name}</div>
              <div><span className="text-slate-400">Status:</span> <StatusBadge status={viewing.status} /></div>
              <div><span className="text-slate-400">Fulfilment:</span> {viewing.fulfilment}</div>
              {viewing.prescription_reference && (
                <div><span className="text-slate-400">Prescription:</span> <span className="font-mono">{viewing.prescription_reference}</span></div>
              )}
              {viewing.approved_by_name && (
                <div><span className="text-slate-400">Approved by:</span> {viewing.approved_by_name}</div>
              )}
              {viewing.hold_expires_at && (
                <div><span className="text-slate-400">Hold until:</span> {new Date(viewing.hold_expires_at).toLocaleString()}</div>
              )}
            </div>
            {viewing.requires_prescription_at_pickup && (
              <div className="text-xs bg-amber-50 text-amber-700 rounded-lg px-3 py-2">
                ⚠ Contains prescription-only items — verify the prescription at handover.
              </div>
            )}
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-400">
                  <th className="py-1">Item</th><th>Qty</th><th className="text-right">Line (Rs.)</th>
                </tr>
              </thead>
              <tbody>
                {(viewing.items || []).map((i, idx) => (
                  <tr key={idx} className="border-t border-slate-100">
                    <td className="py-1.5">{i.name}</td>
                    <td>{i.quantity} {i.unit}</td>
                    <td className="text-right">{i.line_total?.toLocaleString()}</td>
                  </tr>
                ))}
                <tr className="border-t border-slate-200 font-semibold">
                  <td className="py-1.5" colSpan={2}>Total</td>
                  <td className="text-right">{viewing.total?.toLocaleString()}</td>
                </tr>
              </tbody>
            </table>
            <div>
              <div className="text-xs uppercase tracking-wider text-slate-400 font-semibold mb-1">History</div>
              <ul className="text-xs text-slate-500 space-y-1">
                {(viewing.history || []).map((h, idx) => (
                  <li key={idx}>
                    {h.at ? new Date(h.at).toLocaleString() : ''} — <b>{h.status}</b>
                    {h.by_name ? ` by ${h.by_name}` : ''}{h.note ? ` · ${h.note}` : ''}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
