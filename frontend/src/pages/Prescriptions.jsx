import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import Modal from '../components/Modal.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

const STATUSES = ['received', 'in_review', 'quoted', 'approved', 'rejected', 'cancelled'];

const STATUS_STYLES = {
  received: 'bg-sky-50 text-sky-700',
  in_review: 'bg-amber-50 text-amber-700',
  quoted: 'bg-violet-50 text-violet-700',
  approved: 'bg-emerald-50 text-emerald-700',
  rejected: 'bg-rose-50 text-rose-700',
  cancelled: 'bg-slate-100 text-slate-500',
};

function StatusBadge({ status }) {
  return (
    <span className={`inline-block text-xs font-medium rounded-lg px-2 py-1 ${STATUS_STYLES[status] || ''}`}>
      {status?.replace('_', ' ')}
    </span>
  );
}

export default function Prescriptions() {
  const qc = useQueryClient();
  const { user, activeBranchId } = useAuth();
  const branchParam = user?.role === 'admin' ? activeBranchId : '';
  const [statusFilter, setStatusFilter] = useState('');
  const [reviewing, setReviewing] = useState(null);

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['prescriptions', statusFilter, branchParam],
    queryFn: async () => (await api.get('/prescriptions', {
      params: {
        ...(statusFilter ? { status: statusFilter } : {}),
        ...(branchParam ? { branch_id: branchParam } : {}),
      },
    })).data,
  });

  return (
    <div>
      <PageHeader
        title="Prescriptions"
        description="Photos sent by customers in chat. Review, build a priced quote, or reject — every decision is recorded under your name."
        actions={
          <select className="input w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}
          </select>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['reference', 'customer_name', 'customer_phone', 'branch_name']}
        searchPlaceholder="Search prescriptions…"
        columns={[
          { key: 'reference', header: 'Ref', width: '100px', render: (r) => (
            <span className="font-mono text-xs font-medium text-slate-700">{r.reference}</span>
          ) },
          { key: 'customer_name', header: 'Customer', render: (r) => (
            <div>
              <div className="font-medium text-slate-800">{r.customer_name || '—'}</div>
              <div className="text-xs text-slate-500">{r.customer_phone}</div>
            </div>
          ) },
          { key: 'branch_name', header: 'Branch' },
          { key: 'status', header: 'Status', width: '110px', render: (r) => <StatusBadge status={r.status} /> },
          { key: 'quote', header: 'Quote (Rs.)', width: '110px', render: (r) => (
            r.quote ? r.quote.total?.toLocaleString() : '—'
          ) },
          { key: 'created_at', header: 'Received', width: '110px', render: (r) => (
            r.created_at ? new Date(r.created_at).toLocaleString() : '—'
          ) },
          { key: '_actions', header: '', width: '90px', render: (r) => (
            <button className="btn-secondary text-xs" onClick={() => setReviewing(r)}>Open</button>
          ) },
        ]}
      />

      <ReviewModal
        open={!!reviewing}
        prescription={reviewing}
        onClose={() => setReviewing(null)}
        onChanged={() => {
          qc.invalidateQueries({ queryKey: ['prescriptions'] });
          setReviewing(null);
        }}
      />
    </div>
  );
}

function ReviewModal({ open, prescription, onClose, onChanged }) {
  const [items, setItems] = useState([]);
  const [note, setNote] = useState('');
  const [reason, setReason] = useState('');
  const [medQuery, setMedQuery] = useState('');

  useEffect(() => {
    if (open) {
      setItems(prescription?.quote?.items?.map((i) => ({
        name: i.name, quantity: i.quantity, unit_price: i.unit_price, medicine_id: i.medicine_id,
      })) || []);
      setNote(prescription?.quote?.note || '');
      setReason('');
      setMedQuery('');
    }
  }, [open, prescription]);

  const { data: medOptions = [] } = useQuery({
    queryKey: ['med-search', medQuery],
    queryFn: async () => (await api.get('/medicines', { params: { q: medQuery } })).data,
    enabled: open && medQuery.length >= 2,
  });

  // The image endpoint needs the bearer token, which a plain <img src> can't
  // send — fetch it as a blob through the axios client instead.
  const { data: imgUrl, isError: imgError } = useQuery({
    queryKey: ['rx-image', prescription?.id],
    enabled: open && !!prescription?.id,
    staleTime: Infinity,
    retry: false,
    queryFn: async () => {
      const resp = await api.get(`/prescriptions/${prescription.id}/image`, { responseType: 'blob' });
      return URL.createObjectURL(resp.data);
    },
  });

  useEffect(() => () => { if (imgUrl) URL.revokeObjectURL(imgUrl); }, [imgUrl]);

  const act = useMutation({
    mutationFn: async (payload) => (await api.patch(`/prescriptions/${prescription.id}`, payload)).data,
    onSuccess: () => { toast.success('Saved'); onChanged(); },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  if (!open || !prescription) return null;
  const editable = ['received', 'in_review'].includes(prescription.status);
  const total = items.reduce((s, i) => s + (Number(i.quantity) || 0) * (Number(i.unit_price) || 0), 0);

  function addMedicine(m) {
    setItems((prev) => [...prev, { name: m.name, quantity: 1, unit_price: m.price ?? 0, medicine_id: m.id }]);
    setMedQuery('');
  }

  function updateItem(idx, patch) {
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, ...patch } : it)));
  }

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={`${prescription.reference} — ${prescription.customer_name || prescription.customer_phone}`}
      maxWidth="max-w-3xl"
      footer={
        <>
          <button className="btn-secondary" onClick={onClose}>Close</button>
          {prescription.status === 'received' && (
            <button className="btn-secondary" disabled={act.isPending}
              onClick={() => act.mutate({ action: 'start_review' })}>
              Start review
            </button>
          )}
          {editable && (
            <>
              <button className="btn-secondary text-rose-600" disabled={act.isPending}
                onClick={() => {
                  if (!reason.trim()) { toast.error('Enter a rejection reason first'); return; }
                  act.mutate({ action: 'reject', reason });
                }}>
                Reject
              </button>
              <button className="btn-primary" disabled={act.isPending || items.length === 0}
                onClick={() => act.mutate({ action: 'quote', items, note })}>
                {act.isPending ? 'Saving…' : `Send quote (Rs. ${total.toLocaleString()})`}
              </button>
            </>
          )}
        </>
      }
    >
      <div className="grid md:grid-cols-2 gap-5">
        <div>
          <div className="text-xs uppercase tracking-wider text-slate-400 font-semibold mb-2">Prescription image</div>
          {imgUrl ? (
            <a href={imgUrl} target="_blank" rel="noreferrer">
              <img
                src={imgUrl}
                alt={`Prescription ${prescription.reference}`}
                className="rounded-lg border border-slate-200 max-h-96 object-contain w-full bg-slate-50"
              />
            </a>
          ) : (
            <div className="text-sm text-slate-500 p-4 border border-slate-200 rounded-lg">
              {imgError
                ? 'Image unavailable (purged by the retention policy or the encryption key changed).'
                : 'Loading image…'}
            </div>
          )}
          <div className="text-xs text-slate-500 mt-2 space-y-1">
            <div>Status: <StatusBadge status={prescription.status} /></div>
            <div>Branch: {prescription.branch_name}</div>
            {prescription.notes && <div>Customer note: {prescription.notes}</div>}
            {prescription.rejected_reason && <div className="text-rose-600">Rejected: {prescription.rejected_reason}</div>}
            {prescription.order_reference && <div>Order: <span className="font-mono">{prescription.order_reference}</span></div>}
          </div>
        </div>

        <div>
          <div className="text-xs uppercase tracking-wider text-slate-400 font-semibold mb-2">Quote</div>
          {editable && (
            <Field label="Add medicine" hint="Search the catalogue; price auto-fills from it.">
              <input className="input" value={medQuery} placeholder="Type 2+ letters…"
                onChange={(e) => setMedQuery(e.target.value)} />
              {medQuery.length >= 2 && medOptions.length > 0 && (
                <div className="border border-slate-200 rounded-lg mt-1 max-h-36 overflow-y-auto divide-y divide-slate-100">
                  {medOptions.slice(0, 8).map((m) => (
                    <button key={m.id} className="w-full text-left px-3 py-1.5 text-sm hover:bg-slate-50"
                      onClick={() => addMedicine(m)}>
                      {m.name} <span className="text-xs text-slate-400">Rs. {m.price} / {m.unit}{m.is_otc ? '' : ' · Rx'}</span>
                    </button>
                  ))}
                </div>
              )}
            </Field>
          )}

          <div className="mt-3 space-y-2">
            {items.length === 0 && <div className="text-sm text-slate-400">No items yet.</div>}
            {items.map((it, idx) => (
              <div key={idx} className="flex items-center gap-2">
                <div className="flex-1 text-sm text-slate-700 truncate">{it.name}</div>
                <input type="number" min="1" className="input w-16 text-sm" value={it.quantity}
                  disabled={!editable}
                  onChange={(e) => updateItem(idx, { quantity: Number(e.target.value) })} />
                <input type="number" min="0" step="0.01" className="input w-24 text-sm" value={it.unit_price}
                  disabled={!editable}
                  onChange={(e) => updateItem(idx, { unit_price: Number(e.target.value) })} />
                {editable && (
                  <button className="btn-ghost p-1.5 text-rose-600"
                    onClick={() => setItems((prev) => prev.filter((_, i) => i !== idx))} aria-label="Remove">
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
            ))}
            {items.length > 0 && (
              <div className="text-right text-sm font-semibold text-slate-800 pt-1 border-t border-slate-100">
                Total: Rs. {total.toLocaleString()}
              </div>
            )}
          </div>

          {editable && (
            <>
              <div className="mt-3">
                <Field label="Note to customer (optional)">
                  <textarea className="input min-h-[60px]" value={note} onChange={(e) => setNote(e.target.value)} />
                </Field>
              </div>
              <div className="mt-3">
                <Field label="Rejection reason (only if rejecting)">
                  <input className="input" value={reason} onChange={(e) => setReason(e.target.value)}
                    placeholder="e.g. prescription not legible / expired" />
                </Field>
              </div>
            </>
          )}
        </div>
      </div>
    </Modal>
  );
}
