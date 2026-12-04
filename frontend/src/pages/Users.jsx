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
  email: '', password: '', full_name: '', role: 'pharmacist', branch_id: '', is_active: true,
};

export default function Users() {
  const qc = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['users'],
    queryFn: async () => (await api.get('/users')).data,
  });
  const { data: branches = [] } = useQuery({
    queryKey: ['branches'],
    queryFn: async () => (await api.get('/branches')).data,
  });
  const branchById = Object.fromEntries(branches.map((b) => [b.id, b]));

  const [editing, setEditing] = useState(null);
  const [confirm, setConfirm] = useState(null);

  const save = useMutation({
    mutationFn: async (p) => {
      const { id, ...rest } = p;
      const payload = { ...rest };
      if (id) {
        if (!payload.password) delete payload.password;
        delete payload.email;
        return (await api.put(`/users/${id}`, payload)).data;
      }
      return (await api.post('/users', payload)).data;
    },
    onSuccess: () => {
      toast.success('Saved');
      qc.invalidateQueries({ queryKey: ['users'] });
      setEditing(null);
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/users/${id}`),
    onSuccess: () => {
      toast.success('Deleted');
      qc.invalidateQueries({ queryKey: ['users'] });
      setConfirm(null);
    },
    onError: (e) => { toast.error(apiErrorMessage(e)); setConfirm(null); },
  });

  return (
    <div>
      <PageHeader
        title="Users"
        description="Admins manage the whole system. Pharmacists are scoped to a single branch."
        actions={
          <button className="btn-primary" onClick={() => setEditing({})}>
            <Plus className="w-4 h-4" /> New user
          </button>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['email', 'full_name', 'role']}
        searchPlaceholder="Search users…"
        columns={[
          { key: 'full_name', header: 'Name' },
          { key: 'email', header: 'Email' },
          {
            key: 'role', header: 'Role', width: '120px',
            render: (r) => r.role === 'admin'
              ? <span className="badge-green">Admin</span>
              : r.role === 'agent'
                ? <span className="badge-amber">AI agent</span>
                : <span className="badge-slate">Pharmacist</span>,
          },
          {
            key: 'branch_id', header: 'Branch',
            render: (r) => branchById[r.branch_id]?.name || (r.role === 'admin' ? '—' : '—'),
          },
          {
            key: 'is_active', header: 'Status', width: '110px',
            render: (r) => r.is_active
              ? <span className="badge-green">Active</span>
              : <span className="badge-rose">Disabled</span>,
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

      <UserModal
        open={!!editing}
        initial={editing}
        branches={branches}
        onClose={() => setEditing(null)}
        onSave={(p) => save.mutate(p)}
        busy={save.isPending}
      />

      <ConfirmDialog
        open={!!confirm}
        title="Delete user?"
        message={`Remove ${confirm?.email} from the system?`}
        onCancel={() => setConfirm(null)}
        onConfirm={() => remove.mutate(confirm.id)}
        busy={remove.isPending}
      />
    </div>
  );
}

function UserModal({ open, initial, branches, onClose, onSave, busy }) {
  const [form, setForm] = useState(empty);
  const isEdit = !!initial?.id;

  useEffect(() => {
    if (open) {
      setForm({
        ...empty,
        ...(initial || {}),
        password: '',
        branch_id: initial?.branch_id || '',
      });
    }
  }, [open, initial]);
  const set = (k, v) => setForm((f) => ({ ...f, [k]: v }));

  const valid =
    form.full_name.trim() &&
    (isEdit || (form.email.trim() && form.password.length >= 6)) &&
    (form.role !== 'pharmacist' || form.branch_id);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={isEdit ? 'Edit user' : 'New user'}
      footer={
        <>
          <button className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button
            className="btn-primary"
            disabled={busy || !valid}
            onClick={() => {
              const payload = {
                id: initial?.id,
                email: form.email,
                password: form.password,
                full_name: form.full_name.trim(),
                role: form.role,
                branch_id: form.role !== 'pharmacist' ? null : form.branch_id,
                is_active: form.is_active,
              };
              onSave(payload);
            }}
          >
            {busy ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <Field label="Full name"><input className="input" value={form.full_name} onChange={(e) => set('full_name', e.target.value)} autoFocus /></Field>
        <Field label="Email">
          <input className="input" type="email" disabled={isEdit} value={form.email} onChange={(e) => set('email', e.target.value)} />
        </Field>
        <Field label={isEdit ? 'New password (leave blank to keep)' : 'Password'}>
          <input className="input" type="password" value={form.password} onChange={(e) => set('password', e.target.value)} placeholder="At least 6 characters" />
        </Field>
        <Field label="Role">
          <select className="input" value={form.role} onChange={(e) => set('role', e.target.value)}>
            <option value="pharmacist">Pharmacist</option>
            <option value="admin">Admin</option>
            {/* Service account of the chat or the voice AI agent. It can call only the agent API. */}
            <option value="agent">AI agent (service account)</option>
          </select>
        </Field>
        <Field label="Branch">
          <select
            className="input"
            value={form.role !== 'pharmacist' ? '' : form.branch_id}
            disabled={form.role !== 'pharmacist'}
            onChange={(e) => set('branch_id', e.target.value)}
          >
            <option value="">{form.role !== 'pharmacist' ? 'All branches' : 'Select branch…'}</option>
            {branches.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Status">
          <select className="input" value={form.is_active ? '1' : '0'} onChange={(e) => set('is_active', e.target.value === '1')}>
            <option value="1">Active</option>
            <option value="0">Disabled</option>
          </select>
        </Field>
      </div>
    </Modal>
  );
}
