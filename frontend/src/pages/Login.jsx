import { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Stethoscope, Loader2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { useAuth } from '../auth/AuthContext.jsx';
import { apiErrorMessage } from '../api/client.js';

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('admin@pharmacy.local');
  const [password, setPassword] = useState('admin123');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (user) {
      const dest = location.state?.from?.pathname || '/';
      navigate(dest, { replace: true });
    }
  }, [user, navigate, location.state]);

  async function onSubmit(e) {
    e.preventDefault();
    setSubmitting(true);
    try {
      await login(email, password);
      toast.success('Welcome back!');
    } catch (err) {
      toast.error(apiErrorMessage(err, 'Login failed'));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2 bg-slate-50">
      <div className="hidden lg:flex flex-col justify-between p-12 bg-gradient-to-br from-brand-600 to-brand-800 text-white">
        <div className="flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-white/15 grid place-items-center">
            <Stethoscope className="w-5 h-5" />
          </div>
          <span className="font-semibold">Pharmacy IMS</span>
        </div>
        <div className="space-y-4 max-w-md">
          <h1 className="text-3xl font-semibold leading-tight">
            Multi-branch pharmacy inventory, in one calm dashboard.
          </h1>
          <p className="text-brand-100/90">
            Track batches, expiries, and transfers across all your branches. Spot
            low-stock and near-expiry items before they become a problem.
          </p>
        </div>
        <div className="text-sm text-brand-100/70">
          Demo build · seed data included on first run
        </div>
      </div>

      <div className="flex items-center justify-center p-6">
        <div className="w-full max-w-sm">
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <div className="w-9 h-9 rounded-lg bg-brand-600 text-white grid place-items-center">
              <Stethoscope className="w-5 h-5" />
            </div>
            <span className="font-semibold text-slate-900">Pharmacy IMS</span>
          </div>

          <h2 className="text-2xl font-semibold text-slate-900">Sign in</h2>
          <p className="text-sm text-slate-500 mt-1">Use your pharmacy credentials to continue.</p>

          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <div>
              <label className="label">Email</label>
              <input
                className="input"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoFocus
                required
              />
            </div>
            <div>
              <label className="label">Password</label>
              <input
                className="input"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button type="submit" disabled={submitting} className="btn-primary w-full">
              {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : 'Sign in'}
            </button>
          </form>

          <div className="mt-6 text-xs text-slate-500 leading-relaxed">
            Default seeded accounts:<br />
            <span className="font-mono">admin@pharmacy.local / admin123</span><br />
            <span className="font-mono">main@pharmacy.local / pharma123</span><br />
            <span className="font-mono">kandy@pharmacy.local / pharma123</span>
          </div>
        </div>
      </div>
    </div>
  );
}
