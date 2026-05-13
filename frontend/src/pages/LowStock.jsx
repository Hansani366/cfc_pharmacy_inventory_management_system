import { useQuery } from '@tanstack/react-query';
import { api } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { PageHeader } from '../components/FormField.jsx';

export default function LowStock() {
  const { user, activeBranchId } = useAuth();
  const branchParam = user?.role === 'admin' ? activeBranchId : '';

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['low-stock', branchParam],
    queryFn: async () => (await api.get('/stock/low', {
      params: branchParam ? { branch_id: branchParam } : {},
    })).data,
  });

  return (
    <div>
      <PageHeader
        title="Low stock"
        description="Medicines at or below their reorder level. Time to reorder."
      />
      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['medicine_name', 'medicine_sku', 'branch_name']}
        searchPlaceholder="Filter…"
        columns={[
          { key: 'medicine_name', header: 'Medicine', render: (r) => (
            <div>
              <div className="font-medium text-slate-800">{r.medicine_name}</div>
              <div className="text-xs text-slate-500">{r.medicine_sku}</div>
            </div>
          ) },
          { key: 'branch_name', header: 'Branch' },
          { key: 'quantity', header: 'On hand', render: (r) => (
            <span className="text-rose-600 font-medium">{r.quantity}</span>
          ) },
          { key: 'reorder_level', header: 'Reorder level' },
          { key: 'unit', header: 'Unit', width: '90px' },
        ]}
      />
    </div>
  );
}
