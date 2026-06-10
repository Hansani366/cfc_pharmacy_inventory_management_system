import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import toast from 'react-hot-toast';
import { api, apiErrorMessage } from '../api/client.js';
import DataTable from '../components/DataTable.jsx';
import { PageHeader } from '../components/FormField.jsx';

const CONSENTS = [
  ['prescription_storage', 'Rx storage'],
  ['reminders', 'Reminders'],
  ['marketing', 'Marketing'],
];

export default function Customers() {
  const qc = useQueryClient();
  const { data: rows = [], isLoading } = useQuery({
    queryKey: ['customers'],
    queryFn: async () => (await api.get('/customers')).data,
  });

  const setConsent = useMutation({
    mutationFn: async ({ phone, key, value }) =>
      (await api.patch(`/customers/${encodeURIComponent(phone)}/consents`, { [key]: value })).data,
    onSuccess: () => {
      toast.success('Consent updated');
      qc.invalidateQueries({ queryKey: ['customers'] });
    },
    onError: (e) => toast.error(apiErrorMessage(e)),
  });

  return (
    <div>
      <PageHeader
        title="Customers"
        description="Chat customers, keyed by WhatsApp number. Only fulfilment data is stored; consents are explicit and revocable (PDPA)."
      />
      <DataTable
        loading={isLoading}
        rows={rows}
        searchKeys={['phone', 'name']}
        searchPlaceholder="Search customers…"
        columns={[
          { key: 'name', header: 'Name', render: (r) => r.name || '—' },
          { key: 'phone', header: 'Phone', render: (r) => <span className="font-mono text-xs">{r.phone}</span> },
          ...CONSENTS.map(([key, label]) => ({
            key, header: label, width: '110px',
            render: (r) => (
              <input
                type="checkbox"
                className="accent-emerald-600 w-4 h-4"
                checked={!!r.consents?.[key]}
                disabled={setConsent.isPending}
                onChange={(e) => setConsent.mutate({ phone: r.phone, key, value: e.target.checked })}
              />
            ),
          })),
          { key: 'last_seen_at', header: 'Last seen', width: '120px', render: (r) => (
            r.last_seen_at ? new Date(r.last_seen_at).toLocaleString() : '—'
          ) },
        ]}
      />
    </div>
  );
}
