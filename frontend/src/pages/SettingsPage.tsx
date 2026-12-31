import React, { useEffect, useState } from 'react';
import { Plus, Shield, UserPlus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { Modal, StatusBadge } from '../components/UI';
import { User } from '../types';

interface AuditItem {
  id: number;
  user_email: string;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  details: Record<string, unknown>;
  created_at: string;
}

export function SettingsPage({
  currentUser,
  darkMode,
  onToggleDark,
  notify,
}: {
  currentUser: User;
  darkMode: boolean;
  onToggleDark: () => void;
  notify: (type: 'success' | 'error', msg: string) => void;
}) {
  const [users, setUsers] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditItem[]>([]);
  const [showUserModal, setShowUserModal] = useState(false);
  const [form, setForm] = useState({ email: '', full_name: '', password: '', role: 'operator' });

  const load = async () => {
    try {
      const [uRes, aRes] = await Promise.all([
        apiRequest<User[]>('/api/auth/users'),
        apiRequest<AuditItem[]>('/api/auth/audit-logs?limit=50'),
      ]);
      setUsers(uRes);
      setAuditLogs(aRes);
    } catch {
      // viewer/operator roles may not have admin access
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/api/auth/users', { method: 'POST', body: JSON.stringify(form) });
      notify('success', 'User created successfully.');
      setShowUserModal(false);
      setForm({ email: '', full_name: '', password: '', role: 'operator' });
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create user.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">System Settings &amp; Security</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage AIM COMPUTERS staff roles (RBAC), appearance preferences, and security audit logs.
        </p>
      </div>

      {/* Business Identity & Theme */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="card p-5 space-y-2 text-sm">
          <h3 className="font-semibold text-base mb-2">Organization Profile</h3>
          <p><span className="text-slate-500">Business:</span> <strong>AIM COMPUTERS</strong></p>
          <p><span className="text-slate-500">Location:</span> Near BHASHYAM School, Tanuku, Andhra Pradesh, India</p>
          <p><span className="text-slate-500">Contact:</span> 9849896951</p>
          <p>
            <span className="text-slate-500">Website:</span>{' '}
            <a className="text-indigo-600 hover:underline" href="https://aim-computers-website-production.up.railway.app" target="_blank" rel="noreferrer">
              aim-computers-website-production.up.railway.app
            </a>
          </p>
        </div>

        <div className="card p-5 flex flex-col justify-between">
          <div>
            <h3 className="font-semibold text-base mb-1">Appearance &amp; Session</h3>
            <p className="text-sm text-slate-500">Signed in as <strong>{currentUser.email}</strong> ({currentUser.role})</p>
          </div>
          <div className="pt-4 flex items-center justify-between">
            <span className="text-sm">Theme: <strong>{darkMode ? 'Dark Mode' : 'Light Mode'}</strong></span>
            <button onClick={onToggleDark} className="btn-secondary">Toggle Light / Dark</button>
          </div>
        </div>
      </div>

      {/* Staff Users RBAC */}
      {currentUser.role === 'admin' && (
        <div className="card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-base flex items-center gap-2"><Shield className="w-4 h-4 text-indigo-600" /> Staff Users &amp; RBAC</h3>
            <button onClick={() => setShowUserModal(true)} className="btn-primary text-xs">
              <UserPlus className="w-3.5 h-3.5" /> Add Staff User
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Name</th>
                  <th className="px-3 py-2">Email</th>
                  <th className="px-3 py-2">Role</th>
                  <th className="px-3 py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {users.map((u) => (
                  <tr key={u.id}>
                    <td className="px-3 py-2 font-medium">{u.full_name}</td>
                    <td className="px-3 py-2">{u.email}</td>
                    <td className="px-3 py-2 capitalize">{u.role}</td>
                    <td className="px-3 py-2"><StatusBadge status={u.is_active ? 'verified' : 'cancelled'} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Security Audit Logs */}
      {auditLogs.length > 0 && (
        <div className="card p-5 space-y-3">
          <h3 className="font-semibold text-base">Recent Security &amp; Compliance Audit Logs</h3>
          <div className="max-h-72 overflow-y-auto divide-y divide-slate-200 dark:divide-slate-800 text-xs">
            {auditLogs.map((a) => (
              <div key={a.id} className="py-2 flex items-center justify-between gap-2">
                <div>
                  <span className="font-semibold text-indigo-600 dark:text-indigo-400">{a.action}</span>
                  <span className="text-slate-500 ml-2">({a.resource_type}{a.resource_id ? ` #${a.resource_id}` : ''})</span>
                </div>
                <div className="text-right text-slate-500">
                  <span>{a.user_email}</span> • <span>{new Date(a.created_at).toLocaleString()}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <Modal open={showUserModal} title="Add Staff Account" onClose={() => setShowUserModal(false)}>
        <form onSubmit={handleCreateUser} className="space-y-4">
          <div>
            <label className="label">Full Name *</label>
            <input className="input" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div>
            <label className="label">Email *</label>
            <input className="input" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <label className="label">Temporary Password (min 8 chars) *</label>
            <input className="input" type="password" minLength={8} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </div>
          <div>
            <label className="label">Role</label>
            <select className="input" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              <option value="operator">Operator (Leads, Calls, Appointments)</option>
              <option value="manager">Manager (Campaigns, Admissions, KB)</option>
              <option value="viewer">Viewer (Read-only)</option>
              <option value="admin">Admin (Full Access &amp; Compliance)</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowUserModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary"><Plus className="w-4 h-4" /> Create User</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
