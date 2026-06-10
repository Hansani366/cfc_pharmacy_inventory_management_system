import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Pill,
  Tag,
  Truck,
  Building2,
  Users,
  Boxes,
  ArrowDownToLine,
  ArrowUpFromLine,
  Repeat,
  AlarmClock,
  AlertTriangle,
  MessageSquareWarning,
  FileImage,
  ShoppingBag,
  Contact,
  X,
} from 'lucide-react';
import { useAuth } from '../auth/AuthContext.jsx';

function Item({ to, icon: Icon, label, end = false }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        [
          'flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition',
          isActive
            ? 'bg-brand-50 text-brand-700'
            : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900',
        ].join(' ')
      }
    >
      <Icon className="w-4 h-4" />
      <span>{label}</span>
    </NavLink>
  );
}

export default function Sidebar({ open, onClose }) {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';

  return (
    <>
      {/* Mobile overlay */}
      <div
        className={`lg:hidden fixed inset-0 bg-slate-900/40 z-30 transition-opacity ${
          open ? 'opacity-100' : 'opacity-0 pointer-events-none'
        }`}
        onClick={onClose}
      />
      <aside
        className={`fixed top-0 left-0 h-full w-64 bg-white border-r border-slate-200 z-40
                    transform transition-transform lg:translate-x-0
                    ${open ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-slate-100">
          <img
            src="/logo.png"
            alt="CFC Health Care Pharmacy"
            className="h-9 w-auto object-contain"
          />
          <button className="lg:hidden btn-ghost p-1.5" onClick={onClose} aria-label="Close menu">
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="px-3 py-4 space-y-6 overflow-y-auto h-[calc(100vh-4rem)]">
          <div className="space-y-1">
            <div className="px-3 text-[11px] uppercase tracking-wider text-slate-400 font-semibold mb-1">
              Overview
            </div>
            <Item to="/" icon={LayoutDashboard} label="Dashboard" end />
          </div>

          <div className="space-y-1">
            <div className="px-3 text-[11px] uppercase tracking-wider text-slate-400 font-semibold mb-1">
              Catalog
            </div>
            <Item to="/medicines" icon={Pill} label="Medicines" />
            <Item to="/categories" icon={Tag} label="Categories" />
            <Item to="/suppliers" icon={Truck} label="Suppliers" />
          </div>

          <div className="space-y-1">
            <div className="px-3 text-[11px] uppercase tracking-wider text-slate-400 font-semibold mb-1">
              Operations
            </div>
            <Item to="/prescriptions" icon={FileImage} label="Prescriptions" />
            <Item to="/orders" icon={ShoppingBag} label="Orders" />
          </div>

          <div className="space-y-1">
            <div className="px-3 text-[11px] uppercase tracking-wider text-slate-400 font-semibold mb-1">
              Inventory
            </div>
            <Item to="/stock" icon={Boxes} label="Stock" />
            <Item to="/stock-in" icon={ArrowDownToLine} label="Stock In" />
            <Item to="/stock-out" icon={ArrowUpFromLine} label="Stock Out" />
            <Item to="/transfers" icon={Repeat} label="Transfers" />
            <Item to="/expiring" icon={AlarmClock} label="Expiring Soon" />
            <Item to="/low-stock" icon={AlertTriangle} label="Low Stock" />
          </div>

          {isAdmin && (
            <div className="space-y-1">
              <div className="px-3 text-[11px] uppercase tracking-wider text-slate-400 font-semibold mb-1">
                Admin
              </div>
              <Item to="/branches" icon={Building2} label="Branches" />
              <Item to="/users" icon={Users} label="Users" />
              <Item to="/customers" icon={Contact} label="Customers" />
              <Item to="/feedback" icon={MessageSquareWarning} label="Feedback" />
            </div>
          )}
        </nav>
      </aside>
    </>
  );
}
