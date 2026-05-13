import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import DataTable from '../components/DataTable.jsx';
import Modal from '../components/Modal.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

const empty = { name: '', contact_person: '', phone: '', email: '', address: '' };

export default function Suppliers() {
  const qc = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['suppliers'],
    queryFn: async () => (await api.get('/suppliers')).data,
  });

  const [editing, setEditing] = useState(null);
  const [confirm, setConfirm] = useState(null);

  const save = useMutation({
    mutationFn: async (p) => {
      const { id, ...rest } = p;
      if (id) return (await api.put(`/suppliers/${id}`, rest)).data;
      return (await api.post('/suppliers', rest)).data;
    },
    onSuccess: () => {
      toast.success('Saved');
      qc.invalidateQueries({ queryKey: ['suppliers'] });
      setEditing(null);
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/suppliers/${id}`),
    onSuccess: () => {
      toast.success('Deleted');
      qc.invalidateQueries({ queryKey: ['suppliers'] });
      setConfirm(null);
    },
    onError: (e) => { toast.error(apiErrorMessage(e)); setConfirm(null); },
  });

  return (
    <div>
      <PageHeader
        title="Suppliers"
        description="Vendors who provide medicines and devices."
        actions={
          <button className="btn-primary" onClick={() => setEditing({})}>
            <Plus className="w-4 h-4" /> New supplier
          </button>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['name', 'contact_person', 'phone', 'email', 'address']}
        searchPlaceholder="Search suppliers…"
        columns={[
          { key: 'name', header: 'Name' },
          { key: 'contact_person', header: 'Contact' },
          { key: 'phone', header: 'Phone' },
          { key: 'email', header: 'Email' },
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

      <SupplierModal
        open={!!editing}
        initial={editing}
        onClose={() => setEditing(null)}
        onSave={(p) => save.mutate(p)}
        busy={save.isPending}
      />

      <ConfirmDialog
        open={!!confirm}
        title="Delete supplier?"
        message={`"${confirm?.name}" will be removed from the supplier list.`}
        onCancel={() => setConfirm(null)}
        onConfirm={() => remove.mutate(confirm.id)}
        busy={remove.isPending}
      />
    </div>
  );
}

function SupplierModal({ open, initial, onClose, onSave, busy }) {
  const [form, setForm] = useState(empty);
  useEffect(() => {
    if (open) setForm({ ...empty, ...(initial || {}) });
  }, [open, initial]);

  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initial?.id ? 'Edit supplier' : 'New supplier'}
      footer={
        <>
          <button className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button
            className="btn-primary"
            disabled={busy || !form.name.trim()}
            onClick={() => onSave({ id: initial?.id, ...form })}
          >
            {busy ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field label="Name"><input className="input" value={form.name} onChange={(e) => set('name', e.target.value)} autoFocus /></Field>
        <Field label="Contact person"><input className="input" value={form.contact_person} onChange={(e) => set('contact_person', e.target.value)} /></Field>
        <Field label="Phone"><input className="input" value={form.phone} onChange={(e) => set('phone', e.target.value)} /></Field>
        <Field label="Email"><input className="input" value={form.email} onChange={(e) => set('email', e.target.value)} /></Field>
        <div className="sm:col-span-2">
          <Field label="Address"><textarea className="input min-h-[70px]" value={form.address} onChange={(e) => set('address', e.target.value)} /></Field>
        </div>
      </div>
    </Modal>
  );
}
