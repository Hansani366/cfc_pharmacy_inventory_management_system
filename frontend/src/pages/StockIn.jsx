import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { ArrowDownToLine } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

export default function StockIn() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const { data: meds = [] } = useQuery({ queryKey: ['medicines'], queryFn: async () => (await api.get('/medicines')).data });
  const { data: branches = [] } = useQuery({ queryKey: ['branches'], queryFn: async () => (await api.get('/branches')).data });
  const { data: suppliers = [] } = useQuery({ queryKey: ['suppliers'], queryFn: async () => (await api.get('/suppliers')).data });

  const today = new Date().toISOString().slice(0, 10);
  const defaultBranch = user?.role === 'pharmacist' ? user.branch_id : '';

  const [form, setForm] = useState({
    medicine_id: '', branch_id: defaultBranch || '', batch_no: '',
    expiry_date: '', quantity: '', cost_price: '', supplier_id: '', note: '',
  });
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const submit = useMutation({
    mutationFn: async () => (await api.post('/stock/in', {
      medicine_id: form.medicine_id,
      branch_id: form.branch_id,
      batch_no: form.batch_no.trim(),
      expiry_date: form.expiry_date,
      quantity: Number(form.quantity),
      cost_price: Number(form.cost_price) || 0,
      supplier_id: form.supplier_id || null,
      note: form.note,
    })).data,
    onSuccess: () => {
      toast.success('Stock added');
      qc.invalidateQueries({ queryKey: ['stock'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      setForm({
        medicine_id: '', branch_id: defaultBranch || '', batch_no: '',
        expiry_date: '', quantity: '', cost_price: '', supplier_id: '', note: '',
      });
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const valid = form.medicine_id && form.branch_id && form.batch_no.trim()
    && form.expiry_date && Number(form.quantity) > 0;

  return (
    <div>
      <PageHeader
        title="Stock In"
        description="Receive a new batch into a branch. Existing batches will have their quantity added."
      />
      <div className="card p-6 max-w-3xl">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-lg bg-brand-50 text-brand-700 grid place-items-center">
            <ArrowDownToLine className="w-5 h-5" />
          </div>
          <div>
            <div className="font-semibold text-slate-800">New incoming batch</div>
            <div className="text-xs text-slate-500">All fields except note are required.</div>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Medicine">
            <select className="input" value={form.medicine_id} onChange={(e) => set('medicine_id', e.target.value)}>
              <option value="">Select medicine…</option>
              {meds.map((m) => <option key={m.id} value={m.id}>{m.name} · {m.sku}</option>)}
            </select>
          </Field>
          <Field label="Branch">
            <select
              className="input"
              value={form.branch_id}
              disabled={user?.role !== 'admin'}
              onChange={(e) => set('branch_id', e.target.value)}
            >
              <option value="">Select branch…</option>
              {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </Field>
          <Field label="Batch number">
            <input className="input" value={form.batch_no} onChange={(e) => set('batch_no', e.target.value)} placeholder="e.g. LOT-2025-A" />
          </Field>
          <Field label="Expiry date">
            <input className="input" type="date" min={today} value={form.expiry_date} onChange={(e) => set('expiry_date', e.target.value)} />
          </Field>
          <Field label="Quantity">
            <input className="input" type="number" min="1" value={form.quantity} onChange={(e) => set('quantity', e.target.value)} />
          </Field>
          <Field label="Cost price per unit (Rs.)">
            <input className="input" type="number" min="0" step="0.01" value={form.cost_price} onChange={(e) => set('cost_price', e.target.value)} />
          </Field>
          <Field label="Supplier">
            <select className="input" value={form.supplier_id} onChange={(e) => set('supplier_id', e.target.value)}>
              <option value="">— Optional —</option>
              {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          <div className="sm:col-span-2">
            <Field label="Note">
              <input className="input" value={form.note} onChange={(e) => set('note', e.target.value)} placeholder="Optional remarks" />
            </Field>
          </div>
        </div>

        <div className="mt-6 flex justify-end">
          <button className="btn-primary" disabled={!valid || submit.isPending} onClick={() => submit.mutate()}>
            {submit.isPending ? 'Saving…' : 'Add to stock'}
          </button>
        </div>
      </div>
    </div>
  );
}
