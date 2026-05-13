import { useQuery } from '@tanstack/react-query';
import { LogOut, Menu, ChevronDown } from 'lucide-react';
import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client.js';
import { useAuth } from '../auth/AuthContext.jsx';

export default function Topbar({ onMenu }) {
  const { user, logout, activeBranchId, switchBranch } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef(null);

  const { data: branches = [] } = useQuery({
    queryKey: ['branches'],
    queryFn: async () => (await api.get('/branches')).data,
  });

  useEffect(() => {
    function onDocClick(e) {
      if (menuRef.current && !menuRef.current.contains(e.target)) setMenuOpen(false);
    }
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const isAdmin = user?.role === 'admin';

  return (
    <header className="h-16 bg-white border-b border-slate-200 flex items-center px-4 lg:px-8 gap-3 sticky top-0 z-20">
      <button className="lg:hidden btn-ghost p-2" onClick={onMenu} aria-label="Open menu">
        <Menu className="w-5 h-5" />
      </button>

      <div className="flex-1" />

      {isAdmin && (
        <div className="hidden sm:flex items-center gap-2">
          <label className="text-xs font-medium text-slate-500">Branch:</label>
          <select
            className="input py-1.5 pr-8 max-w-[18rem]"
            value={activeBranchId}
            onChange={(e) => switchBranch(e.target.value)}
          >
            <option value="">All branches</option>
            {branches.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
        </div>
      )}

      <div className="relative" ref={menuRef}>
        <button
          className="flex items-center gap-2 pl-2 pr-3 py-1.5 rounded-lg hover:bg-slate-100"
          onClick={() => setMenuOpen((v) => !v)}
        >
          <div className="w-8 h-8 rounded-full bg-brand-100 text-brand-700 grid place-items-center text-sm font-semibold">
            {(user?.full_name || user?.email || '?').slice(0, 1).toUpperCase()}
          </div>
          <div className="hidden sm:block text-left leading-tight">
            <div className="text-sm font-medium text-slate-800">{user?.full_name}</div>
            <div className="text-[11px] text-slate-500 capitalize">{user?.role}</div>
          </div>
          <ChevronDown className="w-4 h-4 text-slate-400" />
        </button>
        {menuOpen && (
          <div className="absolute right-0 mt-2 w-56 bg-white border border-slate-200 rounded-lg shadow-lg overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-100">
              <div className="text-sm font-medium text-slate-800 truncate">{user?.full_name}</div>
              <div className="text-xs text-slate-500 truncate">{user?.email}</div>
            </div>
            <button
              className="w-full flex items-center gap-2 px-4 py-2.5 text-sm text-slate-700 hover:bg-slate-50"
              onClick={() => {
                logout();
                navigate('/login');
              }}
            >
              <LogOut className="w-4 h-4" />
              Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
