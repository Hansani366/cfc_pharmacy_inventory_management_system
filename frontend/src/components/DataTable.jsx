import { Search } from 'lucide-react';
import { useMemo, useState } from 'react';
import EmptyState from './EmptyState.jsx';

export default function DataTable({
  columns,
  rows,
  loading,
  emptyTitle = 'No records',
  emptyMessage = 'There is nothing to show here yet.',
  searchKeys,
  searchPlaceholder = 'Search…',
  rightHeader,
  pageSize = 10,
}) {
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);

  const filtered = useMemo(() => {
    if (!q || !searchKeys?.length) return rows || [];
    const needle = q.toLowerCase();
    return (rows || []).filter((r) =>
      searchKeys.some((k) => String(r?.[k] ?? '').toLowerCase().includes(needle)),
    );
  }, [rows, q, searchKeys]);

  const total = filtered.length;
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const safePage = Math.min(page, pages);
  const start = (safePage - 1) * pageSize;
  const slice = filtered.slice(start, start + pageSize);

  return (
    <div className="space-y-3">
      <div className="flex flex-col sm:flex-row sm:items-center gap-3">
        {searchKeys?.length ? (
          <div className="relative max-w-sm flex-1">
            <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
            <input
              className="input pl-9"
              placeholder={searchPlaceholder}
              value={q}
              onChange={(e) => { setQ(e.target.value); setPage(1); }}
            />
          </div>
        ) : <div className="flex-1" />}
        {rightHeader}
      </div>

      <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.key} className="th" style={c.width ? { width: c.width } : undefined}>
                  {c.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading && (
              <tr><td className="td text-slate-400" colSpan={columns.length}>Loading…</td></tr>
            )}
            {!loading && slice.length === 0 && (
              <tr>
                <td colSpan={columns.length} className="td">
                  <EmptyState title={emptyTitle} message={emptyMessage} />
                </td>
              </tr>
            )}
            {!loading && slice.map((row, idx) => (
              <tr key={row.id || idx} className="hover:bg-slate-50">
                {columns.map((c) => (
                  <td key={c.key} className="td">
                    {c.render ? c.render(row) : row[c.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {total > pageSize && (
        <div className="flex items-center justify-between text-sm text-slate-500">
          <div>
            Showing <span className="font-medium text-slate-700">{start + 1}–{Math.min(start + pageSize, total)}</span> of {total}
          </div>
          <div className="flex gap-2">
            <button className="btn-secondary px-3 py-1.5" onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={safePage <= 1}>Prev</button>
            <button className="btn-secondary px-3 py-1.5" onClick={() => setPage((p) => Math.min(pages, p + 1))} disabled={safePage >= pages}>Next</button>
          </div>
        </div>
      )}
    </div>
  );
}
