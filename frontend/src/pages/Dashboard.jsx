import { useQuery } from '@tanstack/react-query';
import {
  Pill, Building2, AlertTriangle, AlarmClock, Boxes, Banknote, Truck, ArrowDownToLine, ArrowUpFromLine, Repeat,
} from 'lucide-react';
import { api } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';
import StatCard from '../components/StatCard.jsx';
import { PageHeader } from '../components/FormField.jsx';
import EmptyState from '../components/EmptyState.jsx';

function fmtMoney(n) {
  return new Intl.NumberFormat('en-LK', { style: 'currency', currency: 'LKR', maximumFractionDigits: 0 }).format(n || 0);
}

function txIcon(type) {
  if (type === 'in') return ArrowDownToLine;
  if (type === 'out') return ArrowUpFromLine;
  return Repeat;
}

function txLabel(type) {
  if (type === 'in') return 'Stock In';
  if (type === 'out') return 'Stock Out';
  if (type === 'transfer_in') return 'Transfer In';
  if (type === 'transfer_out') return 'Transfer Out';
  return type;
}

export default function Dashboard() {
  const { user, activeBranchId } = useAuth();
  const { data, isLoading } = useQuery({
    queryKey: ['dashboard', activeBranchId],
    queryFn: async () => (await api.get('/dashboard', {
      params: activeBranchId ? { branch_id: activeBranchId } : {},
    })).data,
  });

  const t = data?.totals || {};

  return (
    <div>
      <PageHeader
        title={`Welcome${user?.full_name ? `, ${user.full_name.split(' ')[0]}` : ''}`}
        description={
          activeBranchId
            ? 'Showing metrics for the selected branch.'
            : user?.role === 'admin'
              ? 'Showing metrics across all branches. Pick a branch from the top bar to drill in.'
              : 'Showing metrics for your branch.'
        }
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={Pill}      label="Medicines"      value={isLoading ? '—' : t.medicines ?? 0} hint="Catalog items" />
        <StatCard icon={Building2} label="Branches"       value={isLoading ? '—' : t.branches ?? 0} hint="Active locations" tone="slate" />
        <StatCard icon={Truck}     label="Suppliers"      value={isLoading ? '—' : t.suppliers ?? 0} hint="Vendors" tone="slate" />
        <StatCard icon={Boxes}     label="Total Units"    value={isLoading ? '—' : (t.total_units ?? 0).toLocaleString()} hint="In stock" />
        <StatCard icon={AlertTriangle} label="Low Stock"  value={isLoading ? '—' : t.low_stock ?? 0} hint="At or below reorder level" tone="rose" />
        <StatCard icon={AlarmClock}    label="Expiring Soon" value={isLoading ? '—' : t.expiring_soon ?? 0} hint="Within 30 days" tone="amber" />
        <StatCard icon={Banknote}      label="Stock Value"   value={isLoading ? '—' : fmtMoney(t.stock_value)} hint="At cost price" tone="brand" />
      </div>

      <div className="mt-8 grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card p-5 lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">Recent activity</h3>
          {isLoading ? (
            <div className="text-sm text-slate-400">Loading…</div>
          ) : (data?.recent_transactions || []).length === 0 ? (
            <EmptyState title="No activity yet" message="Stock in/out and transfers will show up here." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {(data?.recent_transactions || []).map((tx) => {
                const Icon = txIcon(tx.type);
                return (
                  <li key={tx.id} className="py-3 flex items-start gap-3">
                    <div className="w-9 h-9 rounded-lg bg-slate-100 grid place-items-center text-slate-600">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-medium text-slate-800 truncate">
                        {txLabel(tx.type)} · {tx.medicine_name || '—'} <span className="text-slate-400 font-normal">· batch {tx.batch_no}</span>
                      </div>
                      <div className="text-xs text-slate-500 truncate">
                        {tx.branch_name}
                        {tx.related_branch_name ? ` ↔ ${tx.related_branch_name}` : ''}
                        {tx.note ? ` · ${tx.note}` : ''}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-sm font-semibold text-slate-800">{tx.quantity}</div>
                      <div className="text-[11px] text-slate-400">{tx.created_at ? new Date(tx.created_at).toLocaleString() : ''}</div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Quick tips</h3>
          <ul className="text-sm text-slate-600 space-y-2.5 leading-relaxed list-disc pl-5">
            <li>Use <strong>Stock In</strong> to record incoming batches with their expiry date.</li>
            <li><strong>Transfers</strong> move stock between branches and write an audit trail.</li>
            <li><strong>Low Stock</strong> compares current quantity to each medicine's reorder level.</li>
            <li><strong>Expiring Soon</strong> shows batches expiring within 30 days.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
