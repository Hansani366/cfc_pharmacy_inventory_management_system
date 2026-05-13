import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { Repeat, ArrowRight } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

export default function Transfers() {
  const { user } = useAuth();
  const qc = useQueryClient();

  const defaultFrom = user?.role === 'pharmacist' ? user.branch_id : '';
  const [form, setForm] = useState({
    from_branch_id: defaultFrom || '',
    to_branch_id: '',
    medicine_id: '',
    batch_no: '',
    quantity: '',
    note: '',
  });
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const { data: branches = [] } = useQuery({ queryKey: ['branches'], queryFn: async () => (await api.get('/branches')).data });
  const { data: sourceStock = [] } = useQuery({
    queryKey: ['transfer-source', form.from_branch_id],
    queryFn: async () => (await api.get('/stock', { params: { branch_id: form.from_branch_id } })).data,
    enabled: !!form.from_branch_id,
  });
  const { data: history = [], isLoading: hLoad } = useQuery({
    queryKey: ['transfers'],
    queryFn: async () => (await api.get('/transfers')).data,
  });

  const medicineOptions = useMemo(() => {
    const seen = new Map();
    for (const s of sourceStock) {
      if (s.quantity > 0 && !seen.has(s.medicine_id)) {
        seen.set(s.medicine_id, { id: s.medicine_id, name: s.medicine_name, sku: s.medicine_sku });
      }
    }
    return [...seen.values()];
  }, [sourceStock]);

  const batchOptions = useMemo(
    () => sourceStock.filter((s) => s.medicine_id === form.medicine_id && s.quantity > 0),
    [sourceStock, form.medicine_id],
  );

  const submit = useMutation({
    mutationFn: async () => (await api.post('/transfers', {
      from_branch_id: form.from_branch_id,
      to_branch_id: form.to_branch_id,
      medicine_id: form.medicine_id,
      batch_no: form.batch_no,
      quantity: Number(form.quantity),
      note: form.note,
    })).data,
    onSuccess: () => {
      toast.success('Transfer completed');
      qc.invalidateQueries({ queryKey: ['stock'] });
      qc.invalidateQueries({ queryKey: ['transfer-source'] });
      qc.invalidateQueries({ queryKey: ['transfers'] });
      qc.invalidateQueries({ queryKey: ['dashboard'] });
      setForm((f) => ({ ...f, medicine_id: '', batch_no: '', quantity: '', note: '' }));
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const valid =
    form.from_branch_id && form.to_branch_id && form.from_branch_id !== form.to_branch_id
    && form.medicine_id && form.batch_no && Number(form.quantity) > 0;

  return (
    <div className="space-y-8">
      <PageHeader
        title="Branch transfers"
        description="Move stock from one branch to another. Both sides get an audit entry."
      />

      <div className="card p-6">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-lg bg-brand-50 text-brand-700 grid place-items-center">
            <Repeat className="w-5 h-5" />
          </div>
          <div>
            <div className="font-semibold text-slate-800">New transfer</div>
            <div className="text-xs text-slate-500">Quantity is deducted from source and added to destination atomically.</div>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-5 gap-4 items-end">
          <Field label="From">
            <select
              className="input"
              value={form.from_branch_id}
              disabled={user?.role !== 'admin'}
              onChange={(e) => { set('from_branch_id', e.target.value); set('medicine_id', ''); set('batch_no', ''); }}
            >
              <option value="">Source branch…</option>
              {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </Field>
          <div className="hidden lg:flex justify-center pb-3">
            <ArrowRight className="w-5 h-5 text-slate-400" />
          </div>
          <Field label="To">
            <select className="input" value={form.to_branch_id} onChange={(e) => set('to_branch_id', e.target.value)}>
              <option value="">Destination branch…</option>
              {branches.filter((b) => b.id !== form.from_branch_id).map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </Field>
          <Field label="Medicine">
            <select className="input" value={form.medicine_id} disabled={!form.from_branch_id} onChange={(e) => { set('medicine_id', e.target.value); set('batch_no', ''); }}>
              <option value="">Select medicine…</option>
              {medicineOptions.map((m) => <option key={m.id} value={m.id}>{m.name} · {m.sku}</option>)}
            </select>
          </Field>
          <Field label="Batch">
            <select className="input" value={form.batch_no} disabled={!form.medicine_id} onChange={(e) => set('batch_no', e.target.value)}>
              <option value="">Select batch…</option>
              {batchOptions.map((b) => (
                <option key={b.id} value={b.batch_no}>
                  {b.batch_no} · qty {b.quantity} · exp {b.expiry_date}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Quantity">
            <input className="input" type="number" min="1" value={form.quantity} onChange={(e) => set('quantity', e.target.value)} />
          </Field>
          <div className="lg:col-span-4">
            <Field label="Note">
              <input className="input" value={form.note} onChange={(e) => set('note', e.target.value)} placeholder="Optional remarks" />
            </Field>
          </div>
          <div className="lg:col-span-1 flex justify-end">
            <button className="btn-primary w-full lg:w-auto" disabled={!valid || submit.isPending} onClick={() => submit.mutate()}>
              {submit.isPending ? 'Transferring…' : 'Transfer'}
            </button>
          </div>
        </div>
      </div>

      <div>
        <h3 className="text-sm font-semibold text-slate-800 mb-3">Transfer history</h3>
        <DataTable
          loading={hLoad}
          rows={history}
          searchKeys={['medicine_name', 'medicine_sku', 'batch_no', 'branch_name', 'related_branch_name']}
          searchPlaceholder="Search transfers…"
          columns={[
            { key: 'created_at', header: 'When', render: (r) => r.created_at ? new Date(r.created_at).toLocaleString() : '—' },
            { key: 'type', header: 'Direction', render: (r) => r.type === 'transfer_out'
                ? <span className="badge-rose">Outgoing</span>
                : <span className="badge-green">Incoming</span> },
            { key: 'medicine_name', header: 'Medicine', render: (r) => (
              <div>
                <div className="font-medium text-slate-800">{r.medicine_name}</div>
                <div className="text-xs text-slate-500">{r.medicine_sku}</div>
              </div>
            ) },
            { key: 'batch_no', header: 'Batch' },
            { key: 'quantity', header: 'Qty', width: '80px' },
            { key: 'route', header: 'Route', render: (r) => r.type === 'transfer_out'
              ? `${r.branch_name} → ${r.related_branch_name || '—'}`
              : `${r.related_branch_name || '—'} → ${r.branch_name}` },
            { key: 'user_name', header: 'By' },
          ]}
        />
      </div>
    </div>
  );
}
