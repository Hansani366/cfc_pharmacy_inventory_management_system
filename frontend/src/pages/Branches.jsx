import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Plus, Pencil, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import DataTable from '../components/DataTable.jsx';
import Modal from '../components/Modal.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

const empty = { name: '', address: '', phone: '', manager_name: '', is_active: true };

export default function Branches() {
  const qc = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['branches'],
    queryFn: async () => (await api.get('/branches')).data,
  });

  const [editing, setEditing] = useState(null);
  const [confirm, setConfirm] = useState(null);

  const save = useMutation({
    mutationFn: async (p) => {
      const { id, ...rest } = p;
      if (id) return (await api.put(`/branches/${id}`, rest)).data;
      return (await api.post('/branches', rest)).data;
    },
    onSuccess: () => {
      toast.success('Saved');
      qc.invalidateQueries({ queryKey: ['branches'] });
      setEditing(null);
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/branches/${id}`),
    onSuccess: () => {
      toast.success('Deleted');
      qc.invalidateQueries({ queryKey: ['branches'] });
      setConfirm(null);
    },
    onError: (e) => { toast.error(apiErrorMessage(e)); setConfirm(null); },
  });

  return (
    <div>
      <PageHeader
        title="Branches"
        description="Each branch tracks its own stock. Pharmacists are scoped to one branch."
        actions={
          <button className="btn-primary" onClick={() => setEditing({})}>
            <Plus className="w-4 h-4" /> New branch
          </button>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['name', 'address', 'manager_name', 'phone']}
        searchPlaceholder="Search branches…"
        columns={[
          { key: 'name', header: 'Name' },
          { key: 'address', header: 'Address' },
          { key: 'manager_name', header: 'Manager' },
          { key: 'phone', header: 'Phone' },
          {
            key: 'is_active', header: 'Status', width: '120px',
            render: (r) => r.is_active
              ? <span className="badge-green">Active</span>
              : <span className="badge-slate">Inactive</span>,
          },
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

      <BranchModal
        open={!!editing}
        initial={editing}
        onClose={() => setEditing(null)}
        onSave={(p) => save.mutate(p)}
        busy={save.isPending}
      />

      <ConfirmDialog
        open={!!confirm}
        title="Delete branch?"
        message={`"${confirm?.name}" will be removed. Branches with stock cannot be deleted.`}
        onCancel={() => setConfirm(null)}
        onConfirm={() => remove.mutate(confirm.id)}
        busy={remove.isPending}
      />
    </div>
  );
}

function BranchModal({ open, initial, onClose, onSave, busy }) {
  const [form, setForm] = useState(empty);
  useEffect(() => {
    if (open) setForm({ ...empty, ...(initial || {}) });
  }, [open, initial]);
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initial?.id ? 'Edit branch' : 'New branch'}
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
        <Field label="Manager"><input className="input" value={form.manager_name} onChange={(e) => set('manager_name', e.target.value)} /></Field>
        <Field label="Phone"><input className="input" value={form.phone} onChange={(e) => set('phone', e.target.value)} /></Field>
        <Field label="Status">
          <select className="input" value={form.is_active ? '1' : '0'} onChange={(e) => set('is_active', e.target.value === '1')}>
            <option value="1">Active</option>
            <option value="0">Inactive</option>
          </select>
        </Field>
        <div className="sm:col-span-2">
          <Field label="Address"><textarea className="input min-h-[70px]" value={form.address} onChange={(e) => set('address', e.target.value)} /></Field>
        </div>
      </div>
    </Modal>
  );
}
