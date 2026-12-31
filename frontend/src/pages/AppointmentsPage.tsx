import React, { useEffect, useState } from 'react';
import { Calendar, Check, Plus, X } from 'lucide-react';
import { apiRequest } from '../api/client';
import { EmptyState, ErrorBanner, LoadingState, Modal, StatusBadge } from '../components/UI';
import { Appointment } from '../types';

const APPT_TYPES = [
  'Course Counselling',
  'Institute Visit',
  'Course Admission Discussion',
  'Software Consultation',
  'Technical Discussion',
  'Callback',
];

export function AppointmentsPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [items, setItems] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showModal, setShowModal] = useState(false);

  const [form, setForm] = useState({
    customer_name: '',
    phone_number: '',
    appointment_type: 'Institute Visit',
    scheduled_date: new Date().toISOString().slice(0, 10),
    scheduled_time: '11:00',
    duration_minutes: 30,
    assigned_staff: 'AIM Counselling Desk',
    notes: '',
  });

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<Appointment[]>('/api/appointments');
      setItems(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load appointments.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiRequest('/api/appointments', { method: 'POST', body: JSON.stringify(form) });
      notify('success', 'Appointment confirmed and saved to database.');
      setShowModal(false);
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not schedule appointment.');
    }
  };

  const updateStatus = async (id: number, status: string) => {
    try {
      await apiRequest(`/api/appointments/${id}`, { method: 'PUT', body: JSON.stringify({ status }) });
      notify('success', `Appointment marked as ${status}.`);
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Status update failed.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Appointments & Visits</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Course counselling, institute visits, callbacks, and software consultations with automatic double-booking prevention.
          </p>
        </div>
        <button onClick={() => setShowModal(true)} className="btn-primary">
          <Plus className="w-4 h-4" /> Schedule Appointment
        </button>
      </div>

      {loading ? (
        <LoadingState message="Loading appointments..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : items.length === 0 ? (
        <EmptyState
          title="No appointments scheduled"
          description="Schedule an institute visit, course counselling session, callback, or software consultation."
          action={<button onClick={() => setShowModal(true)} className="btn-primary"><Calendar className="w-4 h-4" /> Schedule Now</button>}
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Customer</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Date & Time</th>
                <th className="px-4 py-3">Assigned Staff</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {items.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-3">
                    <p className="font-semibold">{a.customer_name}</p>
                    <p className="text-xs text-slate-500">{a.phone_number}</p>
                  </td>
                  <td className="px-4 py-3">{a.appointment_type}</td>
                  <td className="px-4 py-3">
                    <p className="font-medium">{a.scheduled_date}</p>
                    <p className="text-xs text-slate-500">{a.scheduled_time} ({a.duration_minutes}m)</p>
                  </td>
                  <td className="px-4 py-3">{a.assigned_staff}</td>
                  <td className="px-4 py-3"><StatusBadge status={a.status} /></td>
                  <td className="px-4 py-3 text-right space-x-1.5">
                    {a.status === 'scheduled' && (
                      <button onClick={() => updateStatus(a.id, 'confirmed')} className="btn-secondary text-xs">
                        <Check className="w-3.5 h-3.5 text-emerald-600" /> Confirm
                      </button>
                    )}
                    {a.status !== 'completed' && a.status !== 'cancelled' && (
                      <>
                        <button onClick={() => updateStatus(a.id, 'completed')} className="btn-secondary text-xs">
                          Complete
                        </button>
                        <button onClick={() => updateStatus(a.id, 'cancelled')} className="btn-secondary text-xs text-rose-600">
                          <X className="w-3.5 h-3.5" /> Cancel
                        </button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={showModal} title="Schedule New Appointment" onClose={() => setShowModal(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="label">Customer Name *</label>
              <input className="input" required value={form.customer_name} onChange={(e) => setForm({ ...form, customer_name: e.target.value })} />
            </div>
            <div>
              <label className="label">Phone Number *</label>
              <input className="input" required value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} placeholder="+91..." />
            </div>
            <div>
              <label className="label">Appointment Type</label>
              <select className="input" value={form.appointment_type} onChange={(e) => setForm({ ...form, appointment_type: e.target.value })}>
                {APPT_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Assigned Staff</label>
              <input className="input" value={form.assigned_staff} onChange={(e) => setForm({ ...form, assigned_staff: e.target.value })} />
            </div>
            <div>
              <label className="label">Date *</label>
              <input type="date" className="input" required value={form.scheduled_date} onChange={(e) => setForm({ ...form, scheduled_date: e.target.value })} />
            </div>
            <div>
              <label className="label">Time (24h HH:MM) *</label>
              <input type="time" className="input" required value={form.scheduled_time} onChange={(e) => setForm({ ...form, scheduled_time: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="label">Notes</label>
            <textarea className="input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Confirm Booking</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
