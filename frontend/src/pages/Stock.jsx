import { useQuery } from '@tanstack/react-query';
import { useMemo, useState } from 'react';
import { api } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { PageHeader } from '../components/FormField.jsx';

function expiryBadge(dateStr) {
  if (!dateStr) return null;
  const d = new Date(dateStr);
  const now = new Date();
  const days = Math.ceil((d - now) / (1000 * 60 * 60 * 24));
  if (days < 0) return <span className="badge-rose">Expired</span>;
  if (days <= 30) return <span className="badge-amber">{days}d left</span>;
  if (days <= 90) return <span className="badge-slate">{days}d</span>;
  return <span className="badge-green">OK</span>;
}

export default function Stock() {
  const { user, activeBranchId } = useAuth();
  const [q, setQ] = useState('');

  const branchParam = user?.role === 'admin' ? activeBranchId : '';

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['stock', branchParam, q],
    queryFn: async () => (await api.get('/stock', {
      params: { ...(branchParam ? { branch_id: branchParam } : {}), ...(q ? { q } : {}) },
    })).data,
  });

  const showBranchCol = user?.role === 'admin' && !branchParam;

  const columns = useMemo(() => [
    { key: 'medicine_name', header: 'Medicine', render: (r) => (
      <div>
        <div className="font-medium text-slate-800">{r.medicine_name}</div>
        <div className="text-xs text-slate-500">{r.medicine_sku}</div>
      </div>
    ) },
    ...(showBranchCol ? [{ key: 'branch_name', header: 'Branch' }] : []),
    { key: 'batch_no', header: 'Batch' },
    { key: 'expiry_date', header: 'Expiry', render: (r) => (
      <div className="flex items-center gap-2">
        <span>{r.expiry_date}</span>
        {expiryBadge(r.expiry_date)}
      </div>
    ) },
    { key: 'quantity', header: 'Qty', width: '90px', render: (r) => (
      <span className={`font-medium ${r.quantity <= (r.reorder_level || 0) ? 'text-rose-600' : 'text-slate-800'}`}>{r.quantity}</span>
    ) },
    { key: 'unit', header: 'Unit', width: '90px' },
    { key: 'cost_price', header: 'Cost', width: '110px', render: (r) => `Rs. ${Number(r.cost_price || 0).toLocaleString()}` },
    { key: 'supplier_name', header: 'Supplier' },
  ], [showBranchCol]);

  return (
    <div>
      <PageHeader
        title="Stock on hand"
        description={branchParam ? 'Stock for the selected branch.' : 'Stock across all your branches.'}
      />

      <DataTable
        loading={isLoading}
        rows={rows}
        searchPlaceholder="Type to filter…"
        searchKeys={['medicine_name', 'medicine_sku', 'batch_no', 'supplier_name']}
        rightHeader={
          <input
            className="input max-w-xs"
            placeholder="Server-side search (name/SKU)…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        }
        columns={columns}
      />
    </div>
  );
}
