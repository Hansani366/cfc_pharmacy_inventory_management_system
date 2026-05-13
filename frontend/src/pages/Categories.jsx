import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, useEffect } from 'react';
import { Plus, Pencil, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import DataTable from '../components/DataTable.jsx';
import Modal from '../components/Modal.jsx';
import ConfirmDialog from '../components/ConfirmDialog.jsx';
import { Field, PageHeader } from '../components/FormField.jsx';

export default function Categories() {
  const qc = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['categories'],
    queryFn: async () => (await api.get('/categories')).data,
  });

  const [editing, setEditing] = useState(null);
  const [confirm, setConfirm] = useState(null);

  const save = useMutation({
    mutationFn: async (payload) => {
      if (payload.id) {
        return (await api.put(`/categories/${payload.id}`, { name: payload.name, description: payload.description })).data;
      }
      return (await api.post('/categories', { name: payload.name, description: payload.description })).data;
    },
    onSuccess: () => {
      toast.success('Saved');
      qc.invalidateQueries({ queryKey: ['categories'] });
      setEditing(null);
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  const remove = useMutation({
    mutationFn: async (id) => api.delete(`/categories/${id}`),
    onSuccess: () => {
      toast.success('Deleted');
      qc.invalidateQueries({ queryKey: ['categories'] });
      setConfirm(null);
    },
    onError: (e) => { toast.error(apiErrorMessage(e)); setConfirm(null); },
  });

  return (
    <div>
      <PageHeader
        title="Categories"
        description="Group medicines by therapeutic class or form."
        actions={
          <button className="btn-primary" onClick={() => setEditing({})}>
            <Plus className="w-4 h-4" /> New category
          </button>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['name', 'description']}
        searchPlaceholder="Search categories…"
        columns={[
          { key: 'name', header: 'Name' },
          { key: 'description', header: 'Description' },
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

      <CategoryModal
        open={!!editing}
        initial={editing}
        onClose={() => setEditing(null)}
        onSave={(payload) => save.mutate(payload)}
        busy={save.isPending}
      />

      <ConfirmDialog
        open={!!confirm}
        title="Delete category?"
        message={`"${confirm?.name}" will be permanently removed.`}
        onCancel={() => setConfirm(null)}
        onConfirm={() => remove.mutate(confirm.id)}
        busy={remove.isPending}
      />
    </div>
  );
}

function CategoryModal({ open, initial, onClose, onSave, busy }) {
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');

  useEffect(() => {
    if (open) {
      setName(initial?.name || '');
      setDescription(initial?.description || '');
    }
  }, [open, initial]);

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={initial?.id ? 'Edit category' : 'New category'}
      footer={
        <>
          <button className="btn-secondary" onClick={onClose} disabled={busy}>Cancel</button>
          <button
            className="btn-primary"
            disabled={busy || !name.trim()}
            onClick={() => onSave({ id: initial?.id, name: name.trim(), description: description.trim() })}
          >
            {busy ? 'Saving…' : 'Save'}
          </button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label="Name">
          <input className="input" value={name} onChange={(e) => setName(e.target.value)} autoFocus />
        </Field>
        <Field label="Description">
          <textarea className="input min-h-[80px]" value={description} onChange={(e) => setDescription(e.target.value)} />
        </Field>
      </div>
    </Modal>
  );
}
