import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { api } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import DataTable from '../components/DataTable.jsx';
import { PageHeader } from '../components/FormField.jsx';

export default function Expiring() {
  const { user, activeBranchId } = useAuth();
  const branchParam = user?.role === 'admin' ? activeBranchId : '';
  const [days, setDays] = useState(30);

  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['expiring', branchParam, days],
    queryFn: async () => (await api.get('/stock/expiring', {
      params: { days, ...(branchParam ? { branch_id: branchParam } : {}) },
    })).data,
  });

  return (
    <div>
      <PageHeader
        title="Expiring soon"
        description="Batches nearing or past their expiry date. Plan write-offs or transfers."
      />
      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['medicine_name', 'medicine_sku', 'batch_no', 'branch_name']}
        searchPlaceholder="Filter…"
        rightHeader={
          <div className="flex items-center gap-2">
            <label className="text-xs text-slate-500">Window:</label>
            <select className="input py-1.5 max-w-[8rem]" value={days} onChange={(e) => setDays(Number(e.target.value))}>
              <option value={7}>7 days</option>
              <option value={30}>30 days</option>
              <option value={60}>60 days</option>
              <option value={90}>90 days</option>
              <option value={180}>6 months</option>
            </select>
          </div>
        }
        columns={[
          { key: 'medicine_name', header: 'Medicine', render: (r) => (
            <div>
              <div className="font-medium text-slate-800">{r.medicine_name}</div>
              <div className="text-xs text-slate-500">{r.medicine_sku}</div>
            </div>
          ) },
          { key: 'branch_name', header: 'Branch' },
          { key: 'batch_no', header: 'Batch' },
          { key: 'expiry_date', header: 'Expiry', render: (r) => {
            const days = Math.ceil((new Date(r.expiry_date) - new Date()) / 86400000);
            return (
              <div className="flex items-center gap-2">
                <span>{r.expiry_date}</span>
                {days < 0
                  ? <span className="badge-rose">Expired</span>
                  : <span className="badge-amber">{days}d left</span>}
              </div>
            );
          } },
          { key: 'quantity', header: 'Qty', width: '80px' },
          { key: 'unit', header: 'Unit', width: '80px' },
        ]}
      />
    </div>
  );
}
