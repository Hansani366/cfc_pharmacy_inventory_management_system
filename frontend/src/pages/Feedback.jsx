import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import DataTable from '../components/DataTable.jsx';
import { PageHeader } from '../components/FormField.jsx';

const STATUSES = ['open', 'in_progress', 'resolved'];

const STATUS_STYLES = {
  open: 'bg-rose-50 text-rose-700',
  in_progress: 'bg-amber-50 text-amber-700',
  resolved: 'bg-emerald-50 text-emerald-700',
};

const CATEGORY_LABELS = {
  complaint: 'Complaint',
  feedback: 'Feedback',
  suggestion: 'Suggestion',
  quality_issue: 'Quality issue',
  other: 'Other',
};

export default function Feedback() {
  const qc = useQueryClient();
  const [statusFilter, setStatusFilter] = useState('');

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['feedback', statusFilter],
    queryFn: async () => (await api.get('/feedback', {
      params: statusFilter ? { status: statusFilter } : {},
    })).data,
  });

  const setStatus = useMutation({
    mutationFn: async ({ id, status }) => (await api.patch(`/feedback/${id}`, { status })).data,
    onSuccess: () => {
      toast.success('Updated');
      qc.invalidateQueries({ queryKey: ['feedback'] });
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  return (
    <div>
      <PageHeader
        title="Customer feedback"
        description="Tickets captured by the chat AI agent and other channels. Triage by status."
        actions={
          <select
            className="input w-44"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>{s.replace('_', ' ')}</option>
            ))}
          </select>
        }
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['reference', 'message', 'customer_name', 'customer_phone', 'branch']}
        searchPlaceholder="Search tickets…"
        columns={[
          { key: 'reference', header: 'Ref', width: '100px', render: (r) => (
            <span className="font-mono text-xs font-medium text-slate-700">{r.reference}</span>
          ) },
          { key: 'category', header: 'Category', width: '120px', render: (r) => (
            CATEGORY_LABELS[r.category] || r.category
          ) },
          { key: 'message', header: 'Message', render: (r) => (
            <div>
              <div className="text-slate-800 whitespace-pre-wrap break-words max-w-xl">{r.message}</div>
              {(r.customer_name || r.customer_phone) && (
                <div className="text-xs text-slate-500 mt-1">
                  {[r.customer_name, r.customer_phone].filter(Boolean).join(' · ')}
                </div>
              )}
            </div>
          ) },
          { key: 'branch', header: 'Branch' },
          { key: 'source', header: 'Source', width: '90px' },
          { key: 'created_at', header: 'Created', width: '110px', render: (r) => (
            r.created_at ? new Date(r.created_at).toLocaleDateString() : '—'
          ) },
          { key: 'status', header: 'Status', width: '150px', render: (r) => (
            <select
              className={`text-xs rounded-lg px-2 py-1 font-medium border-0 ${STATUS_STYLES[r.status] || ''}`}
              value={r.status}
              onChange={(e) => setStatus.mutate({ id: r.id, status: e.target.value })}
              disabled={setStatus.isPending}
            >
              {STATUSES.map((s) => (
                <option key={s} value={s}>{s.replace('_', ' ')}</option>
              ))}
            </select>
          ) },
        ]}
      />
    </div>
  );
}
