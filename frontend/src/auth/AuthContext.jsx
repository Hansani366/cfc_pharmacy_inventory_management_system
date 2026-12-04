import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { api } from '../api/client.js';

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('token'));
  const [loading, setLoading] = useState(!!localStorage.getItem('token'));
  const [activeBranchId, setActiveBranchId] = useState(
    () => localStorage.getItem('activeBranchId') || '',
  );

  useEffect(() => {
    let cancelled = false;
    async function rehydrate() {
      if (!token) {
        setLoading(false);
        return;
      }
      try {
        const { data } = await api.get('/auth/me');
        if (!cancelled) setUser(data);
      } catch {
        if (!cancelled) {
          localStorage.removeItem('token');
          setToken(null);
          setUser(null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    rehydrate();
    return () => {
      cancelled = true;
    };
  }, [token]);

  async function login(email, password) {
    const { data } = await api.post('/auth/login', { email, password });
    // An AI agent service account can call only the agent API. It cannot use these screens.
    if (data.user.role === 'agent') {
      throw new Error('This is an AI agent service account. It cannot sign in to the web app.');
    }
    localStorage.setItem('token', data.access_token);
    setToken(data.access_token);
    setUser(data.user);
    if (data.user.role === 'pharmacist' && data.user.branch_id) {
      setActiveBranchId(data.user.branch_id);
      localStorage.setItem('activeBranchId', data.user.branch_id);
    } else if (data.user.role === 'admin') {
      // admin defaults to "all branches"
      setActiveBranchId('');
      localStorage.removeItem('activeBranchId');
    }
    return data.user;
  }

  function logout() {
    localStorage.removeItem('token');
    localStorage.removeItem('activeBranchId');
    setToken(null);
    setUser(null);
    setActiveBranchId('');
  }

  function switchBranch(branchId) {
    setActiveBranchId(branchId || '');
    if (branchId) localStorage.setItem('activeBranchId', branchId);
    else localStorage.removeItem('activeBranchId');
  }

  const value = useMemo(
    () => ({ user, token, loading, login, logout, activeBranchId, switchBranch }),
    [user, token, loading, activeBranchId],
  );

  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthCtx);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
