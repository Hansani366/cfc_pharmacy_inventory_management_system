import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { ArrowUpFromLine } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

export default function StockOut() {
  const { user, activeBranchId } = useAuth();
  const qc = useQueryClient();

  const defaultBranch = user?.role === 'pharmacist' ? user.branch_id : (activeBranchId || '');
  const [branchId, setBranchId] = useState(defaultBranch || '');

  const { data: branches = [] } = useQuery({ queryKey: ['branches'], queryFn: async () => (await api.get('/branches')).data });
  const { data: stock = [] } = useQuery({
    queryKey: ['stock-out-source', branchId],
    queryFn: async () => (await api.get('/stock', { params: branchId ? { branch_id: branchId } : {} })).data,
    enabled: !!branchId,
  });

  const [form, setForm] = useState({ medicine_id: '', batch_no: '', quantity: '', note: '' });
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const medicineOptions = useMemo(() => {
    const seen = new Map();
    for (const s of stock) {
      if (s.quantity > 0 && !seen.has(s.medicine_id)) {
        seen.set(s.medicine_id, { id: s.medicine_id, name: s.medicine_name, sku: s.medicine_sku });
      }
    }
    return [...seen.values()];
  }, [stock]);

  const batches = useMemo(
    () => stock.filter((s) => s.medicine_id === form.medicine_id && s.quantity > 0),
    [stock, form.medicine_id],
  );

  const submit = useMutation({
    mutationFn: async () => (await api.post('/stock/out', {
      medicine_id: form.medicine_id,
      branch_id: branchId,
      batch_no: form.batch_no,
      quantity: Number(form.quantity),
      note: form.note,
    })).data,
    onSuccess: () => {
      toast.success('Stock dispensed');
      qc.invalidateQueries({ queryKey: ['stock'] });
      qc.invalidateQueries({ queryKey: ['stock-out-source'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      setForm({ medicine_id: '', batch_no: '', quantity: '', note: '' });
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const valid = branchId && form.medicine_id && form.batch_no && Number(form.quantity) > 0;

  return (
    <div>
      <PageHeader
        title="Stock Out"
        description="Dispense or write off stock from a specific batch."
      />
      <div className="card p-6 max-w-3xl">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-lg bg-amber-50 text-amber-700 grid place-items-center">
            <ArrowUpFromLine className="w-5 h-5" />
          </div>
          <div>
            <div className="font-semibold text-slate-800">Dispense from batch</div>
            <div className="text-xs text-slate-500">Pick a branch, then a medicine and one of its batches.</div>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Field label="Branch">
            <select
              className="input"
              value={branchId}
              disabled={user?.role !== 'admin'}
              onChange={(e) => { setBranchId(e.target.value); set('medicine_id', ''); set('batch_no', ''); }}
            >
              <option value="">Select branch…</option>
              {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </Field>
          <Field label="Medicine">
            <select className="input" value={form.medicine_id} onChange={(e) => { set('medicine_id', e.target.value); set('batch_no', ''); }} disabled={!branchId}>
              <option value="">Select medicine…</option>
              {medicineOptions.map((m) => <option key={m.id} value={m.id}>{m.name} · {m.sku}</option>)}
            </select>
          </Field>
          <Field label="Batch">
            <select className="input" value={form.batch_no} onChange={(e) => set('batch_no', e.target.value)} disabled={!form.medicine_id}>
              <option value="">Select batch…</option>
              {batches.map((b) => (
                <option key={b.id} value={b.batch_no}>
                  {b.batch_no} · qty {b.quantity} · exp {b.expiry_date}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Quantity">
            <input className="input" type="number" min="1" value={form.quantity} onChange={(e) => set('quantity', e.target.value)} />
          </Field>
          <div className="sm:col-span-2">
            <Field label="Note">
              <input className="input" value={form.note} onChange={(e) => set('note', e.target.value)} placeholder="e.g. prescription #1234, expired write-off, etc." />
            </Field>
          </div>
        </div>

        <div className="mt-6 flex justify-end">
          <button className="btn-primary" disabled={!valid || submit.isPending} onClick={() => submit.mutate()}>
            {submit.isPending ? 'Saving…' : 'Dispense'}
          </button>
        </div>
      </div>
    </div>
  );
}
