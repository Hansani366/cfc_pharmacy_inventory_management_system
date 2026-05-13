import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import DataTable from '../components/DataTable.jsx';
import Modal from '../components/Modal.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

const empty = {
  name: '', generic_name: '', sku: '', category_id: '', manufacturer: '',
  unit: 'unit', price: 0, reorder_level: 10, description: '',
};

export default function Medicines() {
  const qc = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['medicines'],
    queryFn: async () => (await api.get('/medicines')).data,
  });
  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: async () => (await api.get('/categories')).data,
  });
  const catById = Object.fromEntries(categories.map((c) => [c.id, c]));

  const [editing, setEditing] = useState(null);
  const [confirm, setConfirm] = useState(null);

  const save = useMutation({
    mutationFn: async (p) => {
      const { id, ...rest } = p;
      if (id) return (await api.put(`/medicines/${id}`, rest)).data;
      return (await api.post('/medicines', rest)).data;
    },
    onSuccess: () => {
      toast.success('Saved');
      qc.invalidateQueries({ queryKey: ['medicines'] });
      setEditing(null);
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/medicines/${id}`),
    onSuccess: () => {
      toast.success('Deleted');
      qc.invalidateQueries({ queryKey: ['medicines'] });
      setConfirm(null);
    },
    onError: (e) => { toast.error(apiErrorMessage(e)); setConfirm(null); },
  });

  return (
    <div>
      <PageHeader
        title="Medicines"
        description="Catalog of every medicine and device you carry."
        actions={
          <button className="btn-primary" onClick={() => setEditing({})}>
            <Plus className="w-4 h-4" /> New medicine
          </button>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['name', 'generic_name', 'sku', 'manufacturer']}
        searchPlaceholder="Search by name, SKU, generic…"
        columns={[
          { key: 'name', header: 'Name', render: (r) => (
            <div>
              <div className="font-medium text-slate-800">{r.name}</div>
              <div className="text-xs text-slate-500">{r.generic_name || '—'}</div>
            </div>
          ) },
          { key: 'sku', header: 'SKU' },
          { key: 'category_id', header: 'Category', render: (r) => catById[r.category_id]?.name || '—' },
          { key: 'manufacturer', header: 'Manufacturer' },
          { key: 'unit', header: 'Unit', width: '90px' },
          { key: 'price', header: 'Price', width: '110px', render: (r) => `Rs. ${Number(r.price || 0).toLocaleString()}` },
          { key: 'reorder_level', header: 'Reorder', width: '110px' },
          {
            key: '_actions', header: '', width: '120px',
            render: (r) => (
              <div className="flex justify-end gap-1">
                <button className="btn-ghost p-1.5" onClick={() => setEditing(r)} aria-label="Edit">
                  <Pencil className="w-4 h-4" />
                </button>
                <button className="btn-ghost p-1.5 text-rose-600" onClick={() => setConfirm(r)} aria-label="Delete">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ),
          },
        ]}
      />

      <MedicineModal
        open={!!editing}
        initial={editing}
        categories={categories}
        onClose={() => setEditing(null)}
        onSave={(p) => save.mutate(p)}
        busy={save.isPending}
      />

      <ConfirmDialog
        open={!!confirm}
        title="Delete medicine?"
        message={`"${confirm?.name}" will be removed. Medicines with stock cannot be deleted.`}
        onCancel={() => setConfirm(null)}
        onConfirm={() => remove.mutate(confirm.id)}
        busy={remove.isPending}
      />
    </div>
  );
}

function MedicineModal({ open, initial, categories, onClose, onSave, busy }) {
  const [form, setForm] = useState(empty);
  useEffect(() => {
    if (open) {
      setForm({
        ...empty,
        ...(initial || {}),
        category_id: initial?.category_id || '',
        price: initial?.price ?? 0,
        reorder_level: initial?.reorder_level ?? 10,
      });
    }
  }, [open, initial]);
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const valid = form.name.trim() && form.sku.trim();

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initial?.id ? 'Edit medicine' : 'New medicine'}
      maxWidth="max-w-2xl"
      footer={
        <>
          <button className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button
            className="btn-primary"
            disabled={busy || !valid}
            onClick={() => onSave({
              id: initial?.id,
              ...form,
              category_id: form.category_id || null,
              price: Number(form.price) || 0,
              reorder_level: Number(form.reorder_level) || 0,
            })}
          >
            {busy ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field label="Name"><input className="input" value={form.name} onChange={(e) => set('name', e.target.value)} autoFocus /></Field>
        <Field label="Generic name"><input className="input" value={form.generic_name} onChange={(e) => set('generic_name', e.target.value)} /></Field>
        <Field label="SKU"><input className="input" value={form.sku} onChange={(e) => set('sku', e.target.value)} /></Field>
        <Field label="Category">
          <select className="input" value={form.category_id} onChange={(e) => set('category_id', e.target.value)}>
            <option value="">— None —</option>
            {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
        <Field label="Manufacturer"><input className="input" value={form.manufacturer} onChange={(e) => set('manufacturer', e.target.value)} /></Field>
        <Field label="Unit"><input className="input" value={form.unit} onChange={(e) => set('unit', e.target.value)} placeholder="tablet, bottle…" /></Field>
        <Field label="Price (Rs.)"><input className="input" type="number" min="0" step="0.01" value={form.price} onChange={(e) => set('price', e.target.value)} /></Field>
        <Field label="Reorder level"><input className="input" type="number" min="0" value={form.reorder_level} onChange={(e) => set('reorder_level', e.target.value)} /></Field>
        <div className="sm:col-span-2">
          <Field label="Description"><textarea className="input min-h-[80px]" value={form.description} onChange={(e) => set('description', e.target.value)} /></Field>
        </div>
      </div>
    </Modal>
  );
}
