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

  // Bulk CSV/Excel Import + Auto-Send Free Gmail / WhatsApp + Fast Queue state
  const [showImportModal, setShowImportModal] = useState(false);
  const [importAutoSend, setImportAutoSend] = useState(false);
  const [importAutoEmail, setImportAutoEmail] = useState(true);
  const [importConsentConfirmed, setImportConsentConfirmed] = useState(true);
  const [importing, setImporting] = useState(false);
  const [waApiReady, setWaApiReady] = useState<boolean | null>(null);
  const [gmailStatus, setGmailStatus] = useState<{ configured: boolean; smtp_user?: string | null; status_label: string } | null>(null);
  const [sendingBatchEmail, setSendingBatchEmail] = useState(false);
  const [showFastQueue, setShowFastQueue] = useState(false);
  const [queueIndex, setQueueIndex] = useState(0);
  const [queueSentIds, setQueueSentIds] = useState<number[]>([]);
  const [importReport, setImportReport] = useState<{
    imported: number;
    duplicates_skipped: number;
    invalid_numbers: number;
    dnc_suppressed: number;
    whatsapp_auto_sent: number;
    whatsapp_api_not_configured: number;
    whatsapp_skipped: number;
    whatsapp_failed: number;
    email_auto_sent?: number;
    email_not_configured?: number;
    note: string;
    dispatch_report: Array<{
      lead_id: number;
      full_name: string;
      phone_number: string;
      email?: string | null;
      talk_url: string;
      whatsapp_fallback_url: string;
      delivery_status: string;
      delivery_message: string;
      email_status?: string;
      email_message?: string;
    }>;
  } | null>(null);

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

  const openImportModal = async () => {
    setImportReport(null);
    setShowImportModal(true);
    try {
      const [ints, mailStat] = await Promise.all([
        apiRequest<Array<{ category: string; is_active_provider: boolean; is_configured: boolean; provider_name: string }>>('/api/integrations'),
        apiRequest<{ configured: boolean; smtp_user?: string | null; status_label: string }>('/api/leads/email-status'),
      ]);
      const activeWa = ints.find((i) => i.category === 'whatsapp' && i.is_active_provider) || ints.find((i) => i.category === 'whatsapp');
      setWaApiReady(Boolean(activeWa && activeWa.is_configured && activeWa.provider_name !== 'mock'));
      setGmailStatus(mailStat);
    } catch {
      setWaApiReady(false);
    }
  };

  const handleBatchEmailAll = async () => {
    setSendingBatchEmail(true);
    try {
      const res = await apiRequest<{ sent: number; failed: number; skipped: number }>('/api/leads/send-batch-email', {
        method: 'POST',
      });
      notify('success', `Automatically emailed Alex live call link to ${res.sent} customer(s) (${res.failed} failed, ${res.skipped} skipped)!`);
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Batch email failed.');
    } finally {
      setSendingBatchEmail(false);
    }
  };

  const handleImport = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const qs = new URLSearchParams({
        auto_send_whatsapp: String(importAutoSend),
        auto_send_email: String(importAutoEmail),
        mark_uploaded_consent_verified: String(importConsentConfirmed),
      });
      const res = await apiRequest<NonNullable<typeof importReport>>(`/api/leads/import?${qs.toString()}`, {
        method: 'POST',
        body: fd,
      });
      setImportReport(res);
      const emailSent = res.email_auto_sent ?? 0;
      const emailUnconf = res.email_not_configured ?? 0;
      notify(
        emailUnconf > 0 || res.whatsapp_api_not_configured > 0 ? 'error' : 'success',
        emailSent > 0
          ? `Imported ${res.imported} customers & automatically emailed ${emailSent} call link(s) via Gmail!`
          : res.whatsapp_auto_sent > 0
          ? `Imported ${res.imported} customers & automatically sent ${res.whatsapp_auto_sent} WhatsApp link(s)!`
          : `Imported ${res.imported} customers. ${res.note}`
      );
      loadLeads();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Import failed.');
    } finally {
      setImporting(false);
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

  const universalCallUrl = `${window.location.origin}/call`;

  const copyUniversalBroadcastText = async () => {
    const msg = `నమస్కారం! AIM COMPUTERS లో Computer Courses & Software Solutions గురించి మా AI Assistant అలెక్స్ (Alex) తో నేరుగా లైవ్ వాయిస్ కాల్‌లో మాట్లాడటానికి ఈ లింక్ క్లిక్ చేయండి: ${universalCallUrl}`;
    try {
      await navigator.clipboard.writeText(msg);
      notify('success', 'Copied ready-to-paste WhatsApp Broadcast / Status message with /call link!');
    } catch {
      notify('success', `Broadcast Link: ${universalCallUrl}`);
    }
  };

  const queueEligibleLeads = leads.filter((l) => !l.is_on_dnc && l.talk_token);

  const openFastQueue = () => {
    setQueueIndex(0);
    setQueueSentIds([]);
    setShowFastQueue(true);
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
          <button onClick={openImportModal} className="btn-primary bg-emerald-600 hover:bg-emerald-700">
            <Upload className="w-4 h-4" /> Upload CSV/Excel &amp; Auto-Email
          </button>
          <button onClick={handleBatchEmailAll} disabled={sendingBatchEmail} className="btn-secondary border-indigo-300 text-indigo-700 dark:text-indigo-300">
            {sendingBatchEmail ? 'Sending Emails...' : '📧 Auto-Email All Leads'}
          </button>
          <button onClick={openFastQueue} className="btn-secondary border-emerald-300 text-emerald-700 dark:text-emerald-300">
            <PhoneCall className="w-4 h-4" /> Fast WhatsApp Queue ({queueEligibleLeads.length})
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

      {/* 100% Free Personal WhatsApp Broadcast / Status Universal Call Link Card */}
      <div className="rounded-xl border border-emerald-200 dark:border-emerald-900 bg-emerald-50/70 dark:bg-emerald-950/30 p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm">
          <p className="font-bold text-emerald-900 dark:text-emerald-200">
            📢 100% FREE Universal Broadcast Link — Personal WhatsApp Broadcast / Status (₹0, Unlimited Customers!)
          </p>
          <p className="text-xs text-emerald-800/80 dark:text-emerald-300/80 mt-0.5">
            Send ONE link once to your WhatsApp Broadcast List (256 contacts) or Status — anyone who taps enters their Name &amp; Phone and connects live to Alex automatically:{' '}
            <a href={universalCallUrl} target="_blank" rel="noreferrer" className="font-semibold underline">
              {universalCallUrl}
            </a>
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button onClick={copyUniversalBroadcastText} className="btn-primary bg-emerald-600 hover:bg-emerald-700 text-xs">
            <Link2 className="w-3.5 h-3.5" /> Copy Broadcast Message + Link
          </button>
          <a href={universalCallUrl} target="_blank" rel="noreferrer" className="btn-secondary text-xs">
            Preview /call
          </a>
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

      {/* Bulk CSV/Excel Import & Automatic Free Gmail / WhatsApp Call Link Dispatch Modal */}
      <Modal
        open={showImportModal}
        title="Upload CSV / Excel & Auto-Send Call Links (Free Gmail)"
        onClose={() => setShowImportModal(false)}
        maxWidth="max-w-3xl"
      >
        <div className="space-y-4">
          {gmailStatus?.configured ? (
            <div className="rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 p-3 text-xs text-emerald-900 dark:text-emerald-200">
              <strong>✅ Free Automatic Gmail Ready ({gmailStatus.smtp_user})!</strong> Every customer row with an <code>email</code> column will automatically receive their personal Alex Live Voice Call link by Gmail immediately on upload — 100% free, zero clicks!
            </div>
          ) : (
            <div className="rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-3 text-xs text-amber-900 dark:text-amber-200">
              <strong>1-Time Free Gmail Setup (2 Minutes):</strong> To send automatic call links via Gmail (500/day free, ₹0), add <code>SMTP_USER</code> (your Gmail) and <code>SMTP_PASSWORD</code> (16-char Google App Password from <code>myaccount.google.com/apppasswords</code>) in Render → <strong>Environment</strong>.
            </div>
          )}

          <div className="space-y-2.5 text-sm">
            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                className="mt-1"
                checked={importAutoEmail}
                onChange={(e) => setImportAutoEmail(e.target.checked)}
              />
              <span>
                <strong>Auto-send Free Gmail Call Link immediately on upload (500 free/day)</strong>
                <span className="block text-xs text-slate-500">
                  Sends every customer with an <code>email</code> column their clickable Alex Live Call button automatically in the background!
                </span>
              </span>
            </label>

            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                className="mt-1"
                checked={importAutoSend}
                onChange={(e) => setImportAutoSend(e.target.checked)}
              />
              <span>
                <strong>Also auto-send via WhatsApp Cloud API {waApiReady ? '(Connected)' : '(Optional — requires Meta API keys)'}</strong>
                <span className="block text-xs text-slate-500">
                  Sends via Meta/Twilio WhatsApp API if configured in Render Environment.
                </span>
              </span>
            </label>

            <label className="flex items-start gap-2.5 cursor-pointer">
              <input
                type="checkbox"
                className="mt-1"
                checked={importConsentConfirmed}
                onChange={(e) => setImportConsentConfirmed(e.target.checked)}
              />
              <span>
                <strong>Confirm customers in this file gave opt-in consent</strong>
                <span className="block text-xs text-slate-500">
                  Permanent Do Not Call (DNC) and invalid phone numbers are always skipped automatically.
                </span>
              </span>
            </label>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-1">
            <input ref={fileRef} type="file" accept=".csv,.xlsx" className="hidden" onChange={handleImport} />
            <button
              type="button"
              disabled={importing}
              onClick={() => fileRef.current?.click()}
              className="btn-primary bg-emerald-600 hover:bg-emerald-700"
            >
              <Upload className="w-4 h-4" /> {importing ? 'Uploading & Sending Emails...' : 'Choose CSV or Excel File (.csv / .xlsx)'}
            </button>
            <span className="text-xs text-slate-500">Columns: <code>full_name</code>, <code>phone_number</code>, <code>email</code>, <code>preferred_language</code></span>
          </div>

          {importReport && (
            <div className="space-y-3 pt-3 border-t border-slate-200 dark:border-slate-800">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-center text-xs">
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800">
                  <p className="text-slate-500">Imported</p>
                  <p className="text-lg font-bold">{importReport.imported}</p>
                </div>
                <div className="p-2.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40">
                  <p className="text-emerald-700 dark:text-emerald-300">Emails Sent</p>
                  <p className="text-lg font-bold text-emerald-700 dark:text-emerald-300">{importReport.email_auto_sent ?? 0}</p>
                </div>
                <div className="p-2.5 rounded-lg bg-indigo-50 dark:bg-indigo-950/40">
                  <p className="text-indigo-700 dark:text-indigo-300">WhatsApp Sent</p>
                  <p className="text-lg font-bold text-indigo-700 dark:text-indigo-300">{importReport.whatsapp_auto_sent}</p>
                </div>
                <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40">
                  <p className="text-amber-700 dark:text-amber-300">Needs Config / Skipped</p>
                  <p className="text-lg font-bold text-amber-700 dark:text-amber-300">
                    {(importReport.email_not_configured ?? 0) + importReport.whatsapp_api_not_configured + importReport.whatsapp_skipped}
                  </p>
                </div>
              </div>

              <div className="max-h-60 overflow-y-auto border border-slate-200 dark:border-slate-800 rounded-lg">
                <table className="w-full text-xs text-left">
                  <thead className="bg-slate-50 dark:bg-slate-800 uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Customer</th>
                      <th className="px-3 py-2">Gmail Status</th>
                      <th className="px-3 py-2 text-right">Call Link</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {importReport.dispatch_report.map((row) => (
                      <tr key={row.lead_id}>
                        <td className="px-3 py-2">
                          <p className="font-semibold">{row.full_name}</p>
                          <p className="text-slate-500">{row.phone_number} {row.email ? `• ${row.email}` : '• (no email)'}</p>
                        </td>
                        <td className="px-3 py-2">
                          <StatusBadge status={row.email_status === 'email_sent' ? 'verified' : (row.email_status || row.delivery_status)} />
                          <p className="text-[11px] text-slate-500 mt-0.5">{row.email_message || row.delivery_message}</p>
                        </td>
                        <td className="px-3 py-2 text-right space-x-2">
                          <a href={row.talk_url} target="_blank" rel="noreferrer" className="text-indigo-600 hover:underline">
                            Open
                          </a>
                          <a
                            href={row.whatsapp_fallback_url}
                            target="_blank"
                            rel="noreferrer"
                            className="text-emerald-600 font-semibold hover:underline"
                          >
                            WhatsApp
                          </a>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      </Modal>

      {/* Fast Personal WhatsApp Queue Modal (100% Free, Zero Ban Risk, 2s/customer) */}
      <Modal open={showFastQueue} title="⚡ Fast Personal WhatsApp Queue (100% Free)" onClose={() => setShowFastQueue(false)} maxWidth="max-w-lg">
        {queueEligibleLeads.length === 0 ? (
          <p className="text-sm text-slate-500">No eligible customers in list yet. Add or upload customers first.</p>
        ) : (() => {
          const safeIdx = Math.min(queueIndex, queueEligibleLeads.length - 1);
          const cur = queueEligibleLeads[safeIdx];
          const doneAll = queueSentIds.length >= queueEligibleLeads.length;
          return (
            <div className="space-y-4">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>Customer {safeIdx + 1} of {queueEligibleLeads.length}</span>
                <span className="font-semibold text-emerald-600">Sent: {queueSentIds.length} / {queueEligibleLeads.length}</span>
              </div>
              <div className="w-full h-2 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-emerald-500 transition-all"
                  style={{ width: `${Math.round((queueSentIds.length / queueEligibleLeads.length) * 100)}%` }}
                />
              </div>

              <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-1">
                <p className="text-base font-bold text-slate-900 dark:text-white">{cur.full_name}</p>
                <p className="text-sm text-slate-600 dark:text-slate-300">{cur.phone_number} • {cur.preferred_language}</p>
                <p className="text-xs text-indigo-600 dark:text-indigo-400 break-all pt-1">{getLiveCallUrl(cur)}</p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => {
                    sendWhatsAppCallLink(cur);
                    if (!queueSentIds.includes(cur.id)) setQueueSentIds((prev) => [...prev, cur.id]);
                    if (safeIdx < queueEligibleLeads.length - 1) setQueueIndex(safeIdx + 1);
                  }}
                  className="flex-1 inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold"
                >
                  <PhoneCall className="w-4 h-4" />
                  {safeIdx < queueEligibleLeads.length - 1 ? 'Open WhatsApp & Next →' : 'Open WhatsApp (Last Customer)'}
                </button>
                <button
                  onClick={() => setQueueIndex((i) => Math.min(queueEligibleLeads.length - 1, i + 1))}
                  disabled={safeIdx >= queueEligibleLeads.length - 1}
                  className="btn-secondary text-xs"
                >
                  Skip
                </button>
              </div>

              {doneAll && (
                <p className="text-xs text-center font-semibold text-emerald-600">
                  ✅ All {queueEligibleLeads.length} customers opened in WhatsApp!
                </p>
              )}
            </div>
          );
        })()}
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
