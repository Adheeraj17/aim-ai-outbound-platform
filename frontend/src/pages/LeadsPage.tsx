import React, { useEffect, useRef, useState } from 'react';
import {
  Ban,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  GraduationCap,
  Link2,
  MessageCircle,
  PhoneCall,
  Plus,
  Search,
  Trash2,
  Upload,
  AlertTriangle,
} from 'lucide-react';
import { apiRequest, downloadFile } from '../api/client';
import { EmptyState, ErrorBanner, LoadingState, Modal, StatusBadge } from '../components/UI';
import { Lead } from '../types';

const STATUS_OPTIONS = [
  'New', 'Consent Pending', 'Eligible', 'Call Scheduled', 'Calling',
  'Interested', 'Not Interested', 'Callback Requested', 'Visit Scheduled',
  'Converted', 'Invalid Number', 'Do Not Call',
];
const CUSTOMER_TYPES = [
  'Education Lead',
  'Software Solutions Lead',
  'Student',
  'Parent',
  'Business Owner',
  'Working Professional',
  'Other',
];
const LANGUAGES = ['English', 'Telugu', 'Telugu-English'];
const COURSES = [
  'Basic Computer Skills & Office Automation (MS Office, Internet, Typing)',
  'Python',
  'Java',
  'C++',
  'Full-Stack Web Development',
  'Data Analytics & AI/ML Basics',
  'Hardware, Networking & Cybersecurity Fundamentals',
  'Professional Certification Courses (Job Assistance & Placement Support)',
  'Custom Software & Web Application Development',
  'Mobile App Development (iOS & Android)',
  'Business Automation & Inventory/Billing Software',
  'IT Consulting & Technical Support (SMB)',
];

const EMPTY_FORM = {
  full_name: '',
  phone_number: '',
  email: '',
  customer_type: 'Education Lead',
  preferred_language: 'English',
  interested_course: '',
  business_requirements: '',
  lead_source: 'Manual Entry',
  consent_status: 'pending',
  consent_evidence: '',
  dnd_status: 'unknown',
  preferred_callback_time: '',
  notes: '',
};

export function LeadsPage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [langFilter, setLangFilter] = useState('');
  const [courseFilter, setCourseFilter] = useState('');

  const [showFormModal, setShowFormModal] = useState(false);
  const [editingLead, setEditingLead] = useState<Lead | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);

  const [detailLead, setDetailLead] = useState<Lead | null>(null);
  const [consentModalLead, setConsentModalLead] = useState<Lead | null>(null);
  const [consentEvidence, setConsentEvidence] = useState('');
  const [consentDnd, setConsentDnd] = useState('clear');

  const [admissionLead, setAdmissionLead] = useState<Lead | null>(null);
  const [admissionCourse, setAdmissionCourse] = useState('');
  const [admissionNote, setAdmissionNote] = useState('');

  const [duplicates, setDuplicates] = useState<Array<{ phone_number: string; count: number }>>([]);
  const fileRef = useRef<HTMLInputElement | null>(null);

  const loadLeads = async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set('search', search);
      if (statusFilter) qs.set('status', statusFilter);
      if (typeFilter) qs.set('customer_type', typeFilter);
      if (langFilter) qs.set('preferred_language', langFilter);
      if (courseFilter) qs.set('interested_course', courseFilter);
      const res = await apiRequest<{ total: number; items: Lead[] }>(`/api/leads?${qs.toString()}`);
      setLeads(res.items);
      setTotal(res.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load leads.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLeads();
  }, [statusFilter, typeFilter, langFilter, courseFilter]);

  const openCreate = () => {
    setEditingLead(null);
    setForm(EMPTY_FORM);
    setShowFormModal(true);
  };

  const openEdit = (l: Lead) => {
    setEditingLead(l);
    setForm({
      full_name: l.full_name,
      phone_number: l.phone_number,
      email: l.email || '',
      customer_type: l.customer_type,
      preferred_language: l.preferred_language,
      interested_course: l.interested_course || '',
      business_requirements: l.business_requirements || '',
      lead_source: l.lead_source,
      consent_status: l.consent_status,
      consent_evidence: l.consent_evidence || '',
      dnd_status: l.dnd_status,
      preferred_callback_time: l.preferred_callback_time || '',
      notes: l.notes || '',
    });
    setShowFormModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingLead) {
        await apiRequest(`/api/leads/${editingLead.id}`, {
          method: 'PUT',
          body: JSON.stringify(form),
        });
        notify('success', 'Lead updated successfully.');
      } else {
        const created = await apiRequest<Lead & { duplicate_warning?: boolean }>('/api/leads', {
          method: 'POST',
          body: JSON.stringify(form),
        });
        notify(
          'success',
          created.duplicate_warning
            ? 'Lead added (note: duplicate phone number detected).'
            : 'Lead created successfully.'
        );
      }
      setShowFormModal(false);
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not save lead.');
    }
  };

  const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await apiRequest<{
        imported: number;
        duplicates_skipped: number;
        invalid_numbers: number;
        dnc_suppressed: number;
        consent_pending: number;
      }>('/api/leads/import', { method: 'POST', body: fd });
      notify(
        'success',
        `Imported ${res.imported} leads (${res.consent_pending} consent pending, ${res.duplicates_skipped} duplicates skipped, ${res.dnc_suppressed} DNC suppressed).`
      );
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Import failed.');
    } finally {
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const handleVerifyConsent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!consentModalLead) return;
    try {
      await apiRequest(`/api/leads/${consentModalLead.id}/verify-consent`, {
        method: 'POST',
        body: JSON.stringify({ consent_evidence: consentEvidence, dnd_status: consentDnd }),
      });
      notify('success', `Consent verified for ${consentModalLead.full_name}.`);
      setConsentModalLead(null);
      setConsentEvidence('');
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Consent verification failed.');
    }
  };

  const handleConfirmAdmission = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!admissionLead) return;
    try {
      await apiRequest(`/api/leads/${admissionLead.id}/confirm-admission`, {
        method: 'POST',
        body: JSON.stringify({ course_enrolled: admissionCourse || admissionLead.interested_course, verification_note: admissionNote }),
      });
      notify('success', `Admission manually verified for ${admissionLead.full_name}.`);
      setAdmissionLead(null);
      setAdmissionNote('');
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Could not confirm admission.');
    }
  };

  const handleMarkDnc = async (l: Lead) => {
    try {
      await apiRequest(`/api/leads/${l.id}/mark-dnc?reason=${encodeURIComponent('Admin marked Do Not Call')}`, {
        method: 'POST',
      });
      notify('success', `${l.phone_number} added to permanent Do Not Call list.`);
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to mark DNC.');
    }
  };

  const handleDelete = async (l: Lead) => {
    if (!window.confirm(`Delete lead ${l.full_name}?`)) return;
    try {
      await apiRequest(`/api/leads/${l.id}`, { method: 'DELETE' });
      notify('success', 'Lead deleted.');
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Delete failed.');
    }
  };

  const getLiveCallUrl = (l: Lead) => `${window.location.origin}/talk/${l.talk_token}`;

  const copyCallLink = async (l: Lead) => {
    if (!l.talk_token) return;
    const url = getLiveCallUrl(l);
    try {
      await navigator.clipboard.writeText(url);
      notify('success', `Copied live Alex Voice Call link for ${l.full_name}!`);
    } catch {
      notify('success', `Call Link: ${url}`);
    }
  };

  const sendWhatsAppCallLink = (l: Lead) => {
    if (!l.talk_token) return;
    const url = getLiveCallUrl(l);
    const digits = l.phone_number.replace(/[^\d]/g, '');
    const msg = `నమస్కారం ${l.full_name} గారు! AIM COMPUTERS AI Assistant అలెక్స్ (Alex) తో నేరుగా మాట్లాడటానికి ఈ లింక్ క్లిక్ చేయండి: ${url}`;
    window.open(`https://wa.me/${digits}?text=${encodeURIComponent(msg)}`, '_blank', 'noopener,noreferrer');
  };

  const openDetail = async (id: number) => {
    try {
      const detail = await apiRequest<Lead>(`/api/leads/${id}`);
      setDetailLead(detail);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to load lead details.');
    }
  };

  const checkDuplicates = async () => {
    try {
      const res = await apiRequest<{ duplicate_groups: Array<{ phone_number: string; count: number }> }>('/api/leads/duplicates');
      setDuplicates(res.duplicate_groups);
      notify('success', res.duplicate_groups.length ? `Found ${res.duplicate_groups.length} duplicate phone group(s).` : 'No duplicate phone numbers found.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Duplicate scan failed.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Lead Management ({total})</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Imported or newly added leads are never auto-called until verifiable consent and TRAI DND checks pass.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input ref={fileRef} type="file" accept=".csv,.xlsx" className="hidden" onChange={handleImport} />
          <button onClick={() => fileRef.current?.click()} className="btn-secondary">
            <Upload className="w-4 h-4" /> Import CSV / Excel
          </button>
          <button onClick={() => downloadFile('/api/leads/export?format=csv', 'aim_computers_leads.csv')} className="btn-secondary">
            <Download className="w-4 h-4" /> Export CSV
          </button>
          <button onClick={() => downloadFile('/api/leads/export?format=xlsx', 'aim_computers_leads.xlsx')} className="btn-secondary">
            <Download className="w-4 h-4" /> Excel
          </button>
          <button onClick={checkDuplicates} className="btn-secondary">
            <AlertTriangle className="w-4 h-4" /> Duplicates
          </button>
          <button onClick={openCreate} className="btn-primary">
            <Plus className="w-4 h-4" /> Add Lead
          </button>
        </div>
      </div>

      {duplicates.length > 0 && (
        <div className="rounded-xl border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/40 p-3.5 text-sm text-amber-900 dark:text-amber-200">
          Duplicate phone numbers found: {duplicates.map((d) => `${d.phone_number} (${d.count}x)`).join(', ')}
        </div>
      )}

      {/* Search & Filters */}
      <div className="card p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        <div className="lg:col-span-2 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            className="input pl-9"
            placeholder="Search by name, phone, or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadLeads()}
          />
        </div>
        <select className="input" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Statuses</option>
          {STATUS_OPTIONS.map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <select className="input" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All Customer Types</option>
          {CUSTOMER_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <select className="input" value={langFilter} onChange={(e) => setLangFilter(e.target.value)}>
          <option value="">All Languages</option>
          {LANGUAGES.map((l) => <option key={l} value={l}>{l}</option>)}
        </select>
        <div className="flex gap-2">
          <select className="input" value={courseFilter} onChange={(e) => setCourseFilter(e.target.value)}>
            <option value="">All Courses</option>
            {COURSES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <button onClick={loadLeads} className="btn-primary px-3">Go</button>
        </div>
      </div>

      {loading ? (
        <LoadingState message="Loading leads..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={loadLeads} />
      ) : leads.length === 0 ? (
        <EmptyState
          title="No leads found"
          description="Add your first prospective student, parent, or business owner lead, or import a CSV/Excel spreadsheet."
          action={<button onClick={openCreate} className="btn-primary"><Plus className="w-4 h-4" /> Add Lead</button>}
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/70 text-xs uppercase text-slate-500 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3">Lead</th>
                <th className="px-4 py-3">Type / Language</th>
                <th className="px-4 py-3">Course / Requirements</th>
                <th className="px-4 py-3">Consent & DND</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {leads.map((l) => (
                <tr key={l.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-3">
                    <p className="font-semibold text-slate-900 dark:text-white">{l.full_name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">{l.phone_number}</p>
                  </td>
                  <td className="px-4 py-3">
                    <p className="text-slate-800 dark:text-slate-200">{l.customer_type}</p>
                    <p className="text-xs text-slate-500">{l.preferred_language}</p>
                  </td>
                  <td className="px-4 py-3 max-w-xs">
                    <p className="truncate text-slate-800 dark:text-slate-200">{l.interested_course || '—'}</p>
                    {l.business_requirements && (
                      <p className="text-xs text-slate-500 truncate">{l.business_requirements}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      <StatusBadge status={l.consent_status} />
                      <StatusBadge status={l.dnd_status} />
                    </div>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={l.status} />
                    {l.is_admission_confirmed && (
                      <span className="block text-[11px] text-emerald-600 font-medium mt-0.5">Admission Verified</span>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center justify-end gap-1">
                      {l.talk_token && !l.is_on_dnc && (
                        <>
                          <button
                            onClick={() => sendWhatsAppCallLink(l)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold transition-colors"
                            title="Send Live Alex Voice Call link to this customer on WhatsApp"
                          >
                            <PhoneCall className="w-3.5 h-3.5" /> Call
                          </button>
                          <button
                            onClick={() => copyCallLink(l)}
                            className="p-1.5 rounded hover:bg-indigo-50 dark:hover:bg-indigo-950"
                            title="Copy Shareable Live Voice Call Link"
                          >
                            <Link2 className="w-4 h-4 text-indigo-600" />
                          </button>
                          <a
                            href={`/talk/${l.talk_token}`}
                            target="_blank"
                            rel="noreferrer"
                            className="p-1.5 rounded hover:bg-emerald-50 dark:hover:bg-emerald-950"
                            title="Preview Live Call Link directly in browser"
                          >
                            <MessageCircle className="w-4 h-4 text-emerald-600" />
                          </a>
                        </>
                      )}
                      <button onClick={() => openDetail(l.id)} className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800" title="View Details">
                        <Eye className="w-4 h-4 text-slate-500" />
                      </button>
                      {l.consent_status !== 'verified' && !l.is_on_dnc && (
                        <button
                          onClick={() => { setConsentModalLead(l); setConsentEvidence(l.consent_evidence || 'Walk-in inquiry form signed'); }}
                          className="p-1.5 rounded hover:bg-emerald-50 dark:hover:bg-emerald-950"
                          title="Verify Consent"
                        >
                          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                        </button>
                      )}
                      {!l.is_admission_confirmed && !l.is_on_dnc && (
                        <button
                          onClick={() => { setAdmissionLead(l); setAdmissionCourse(l.interested_course || 'Python Programming'); }}
                          className="p-1.5 rounded hover:bg-indigo-50 dark:hover:bg-indigo-950"
                          title="Manually Verify Admission"
                        >
                          <GraduationCap className="w-4 h-4 text-indigo-600" />
                        </button>
                      )}
                      <button onClick={() => openEdit(l)} className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800" title="Edit">
                        <Edit3 className="w-4 h-4 text-slate-500" />
                      </button>
                      {!l.is_on_dnc && (
                        <button onClick={() => handleMarkDnc(l)} className="p-1.5 rounded hover:bg-rose-50 dark:hover:bg-rose-950" title="Add to Do Not Call">
                          <Ban className="w-4 h-4 text-rose-500" />
                        </button>
                      )}
                      <button onClick={() => handleDelete(l)} className="p-1.5 rounded hover:bg-rose-50 dark:hover:bg-rose-950" title="Delete">
                        <Trash2 className="w-4 h-4 text-slate-400 hover:text-rose-600" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Add / Edit Lead Modal */}
      <Modal open={showFormModal} title={editingLead ? 'Edit Lead' : 'Add New Lead'} onClose={() => setShowFormModal(false)} maxWidth="max-w-2xl">
        <form onSubmit={handleSave} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Full Name *</label>
            <input className="input" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="e.g., Ravi Kumar" />
          </div>
          <div>
            <label className="label">Phone Number (India +91 / 10-digit) *</label>
            <input className="input" required value={form.phone_number} onChange={(e) => setForm({ ...form, phone_number: e.target.value })} placeholder="+919849896951" />
          </div>
          <div>
            <label className="label">Email (Optional)</label>
            <input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <label className="label">Customer Type</label>
            <select className="input" value={form.customer_type} onChange={(e) => setForm({ ...form, customer_type: e.target.value })}>
              {CUSTOMER_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Preferred Language</label>
            <select className="input" value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}>
              {LANGUAGES.map((l) => <option key={l} value={l}>{l}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Interested Course</label>
            <select className="input" value={form.interested_course} onChange={(e) => setForm({ ...form, interested_course: e.target.value })}>
              <option value="">Not specified</option>
              {COURSES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Lead Source</label>
            <input className="input" value={form.lead_source} onChange={(e) => setForm({ ...form, lead_source: e.target.value })} />
          </div>
          <div>
            <label className="label">Preferred Callback Time</label>
            <input className="input" value={form.preferred_callback_time} onChange={(e) => setForm({ ...form, preferred_callback_time: e.target.value })} placeholder="e.g., Tomorrow 11 AM" />
          </div>
          <div>
            <label className="label">Consent Status</label>
            <select className="input" value={form.consent_status} onChange={(e) => setForm({ ...form, consent_status: e.target.value })}>
              <option value="pending">Pending</option>
              <option value="verified">Verified</option>
              <option value="unknown">Unknown</option>
            </select>
          </div>
          <div>
            <label className="label">DND Status</label>
            <select className="input" value={form.dnd_status} onChange={(e) => setForm({ ...form, dnd_status: e.target.value })}>
              <option value="unknown">Unknown</option>
              <option value="clear">Clear (Non-DND)</option>
              <option value="registered_dnd">Registered DND</option>
              <option value="override_consented">Override Consented</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="label">Consent Evidence / Reference</label>
            <input className="input" value={form.consent_evidence} onChange={(e) => setForm({ ...form, consent_evidence: e.target.value })} placeholder="e.g., Website inquiry form submission ID #1042" />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Business Requirements (for Software Leads)</label>
            <textarea className="input" rows={2} value={form.business_requirements} onChange={(e) => setForm({ ...form, business_requirements: e.target.value })} placeholder="e.g., Billing & inventory software for retail store" />
          </div>
          <div className="sm:col-span-2">
            <label className="label">Internal Notes</label>
            <textarea className="input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </div>
          <div className="sm:col-span-2 flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setShowFormModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">{editingLead ? 'Save Changes' : 'Create Lead'}</button>
          </div>
        </form>
      </Modal>

      {/* Verify Consent Modal */}
      <Modal open={!!consentModalLead} title="Verify Customer Consent" onClose={() => setConsentModalLead(null)}>
        <form onSubmit={handleVerifyConsent} className="space-y-4">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Confirm verifiable consent for <strong>{consentModalLead?.full_name}</strong> ({consentModalLead?.phone_number}) before marking eligible for AI outbound calls.
          </p>
          <div>
            <label className="label">Consent Evidence / Reference *</label>
            <input className="input" required value={consentEvidence} onChange={(e) => setConsentEvidence(e.target.value)} placeholder="e.g., Signed inquiry slip / Website opt-in timestamp" />
          </div>
          <div>
            <label className="label">TRAI DND Verification Status</label>
            <select className="input" value={consentDnd} onChange={(e) => setConsentDnd(e.target.value)}>
              <option value="clear">Clear (Non-DND)</option>
              <option value="override_consented">DND Override with Explicit Consent</option>
              <option value="registered_dnd">Registered DND (Will Remain Blocked)</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setConsentModalLead(null)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Verify Consent</button>
          </div>
        </form>
      </Modal>

      {/* Manual Admission Confirmation Modal */}
      <Modal open={!!admissionLead} title="Confirm Verified Admission" onClose={() => setAdmissionLead(null)}>
        <form onSubmit={handleConfirmAdmission} className="space-y-4">
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Conversions are only recorded after human verification. Confirm enrollment for <strong>{admissionLead?.full_name}</strong>.
          </p>
          <div>
            <label className="label">Course Enrolled</label>
            <select className="input" value={admissionCourse} onChange={(e) => setAdmissionCourse(e.target.value)}>
              {COURSES.map((c) => <option key={c} value={c}>{c}</option>)}
              <option value="Software Project Contract">Software Project Contract</option>
            </select>
          </div>
          <div>
            <label className="label">Verification Note / Receipt Ref *</label>
            <input className="input" required value={admissionNote} onChange={(e) => setAdmissionNote(e.target.value)} placeholder="e.g., Admission form & receipt #AIM-2026-014" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setAdmissionLead(null)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Confirm Admission</button>
          </div>
        </form>
      </Modal>

      {/* Lead Detail & Interaction History Modal */}
      <Modal open={!!detailLead} title={`Lead Profile — ${detailLead?.full_name}`} onClose={() => setDetailLead(null)} maxWidth="max-w-2xl">
        {detailLead && (
          <div className="space-y-4 text-sm">
            <div className="grid grid-cols-2 gap-3 bg-slate-50 dark:bg-slate-800/60 p-4 rounded-xl">
              <div><span className="text-slate-500">Phone:</span> <strong>{detailLead.phone_number}</strong></div>
              <div><span className="text-slate-500">Status:</span> <StatusBadge status={detailLead.status} /></div>
              <div><span className="text-slate-500">Type:</span> {detailLead.customer_type}</div>
              <div><span className="text-slate-500">Language:</span> {detailLead.preferred_language}</div>
              <div><span className="text-slate-500">Course:</span> {detailLead.interested_course || '—'}</div>
              <div><span className="text-slate-500">Consent:</span> <StatusBadge status={detailLead.consent_status} /></div>
            </div>
            {detailLead.eligibility && (
              <div className={`p-3 rounded-lg border text-xs ${detailLead.eligibility.eligible ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/40 dark:border-emerald-800 dark:text-emerald-200' : 'bg-amber-50 border-amber-200 text-amber-800 dark:bg-amber-950/40 dark:border-amber-800 dark:text-amber-200'}`}>
                <strong>Calling Eligibility:</strong>{' '}
                {detailLead.eligibility.eligible ? 'Eligible for compliant outbound calls.' : detailLead.eligibility.reasons.join(' | ')}
              </div>
            )}
            <div>
              <h4 className="font-semibold mb-2">Call Interaction History ({detailLead.calls?.length || 0})</h4>
              {detailLead.calls && detailLead.calls.length > 0 ? (
                <div className="space-y-2">
                  {detailLead.calls.map((c) => (
                    <div key={c.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800">
                      <div className="flex justify-between">
                        <span className="font-medium">Call #{c.id} ({c.detected_language}) {c.is_test_call ? '[TEST]' : ''}</span>
                        <StatusBadge status={c.outcome || c.call_status} />
                      </div>
                      <p className="text-xs text-slate-500 mt-1">{c.summary || 'No summary'}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">No calls made to this lead yet.</p>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
