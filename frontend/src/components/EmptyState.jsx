import { Inbox } from 'lucide-react';

export default function EmptyState({ icon: Icon = Inbox, title, message, action }) {
  return (
    <div className="text-center py-12">
      <div className="mx-auto w-12 h-12 rounded-full bg-slate-100 grid place-items-center text-slate-500">
        <Icon className="w-5 h-5" />
      </div>
      <div className="mt-3 text-sm font-semibold text-slate-800">{title}</div>
      {message && <div className="mt-1 text-sm text-slate-500">{message}</div>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
