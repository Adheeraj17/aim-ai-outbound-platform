import React, { useEffect, useState } from 'react';
import { Edit3, Plus, Search, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { ErrorBanner, LoadingState, Modal } from '../components/UI';
import { KBItem } from '../types';

const KB_CATEGORIES = [
  'course', 'fees', 'timings', 'service', 'faq', 'location', 'contact', 'business_info', 'promotion', 'availability',
];

export function KnowledgeBasePage({ notify }: { notify: (type: 'success' | 'error', msg: string) => void }) {
  const [items, setItems] = useState<KBItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [categoryFilter, setCategoryFilter] = useState('');

  const [ragQuery, setRagQuery] = useState('');
  const [ragMatches, setRagMatches] = useState<Array<{ id: number; title: string; category: string; content: string; score: number }>>([]);

  const [showModal, setShowModal] = useState(false);
  const [editing, setEditing] = useState<KBItem | null>(null);
  const [form, setForm] = useState({
    category: 'course',
    title: '',
    content: '',
    language: 'English',
    tags: '',
    is_active: true,
  });

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = categoryFilter ? `?category=${categoryFilter}` : '';
      const res = await apiRequest<KBItem[]>(`/api/knowledge-base${qs}`);
      setItems(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load knowledge base.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [categoryFilter]);

  const openCreate = () => {
    setEditing(null);
    setForm({ category: 'course', title: '', content: '', language: 'English', tags: '', is_active: true });
    setShowModal(true);
  };

  const openEdit = (item: KBItem) => {
    setEditing(item);
    setForm({
      category: item.category,
      title: item.title,
      content: item.content,
      language: item.language,
      tags: item.tags.join(', '),
      is_active: item.is_active,
    });
    setShowModal(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      ...form,
      tags: form.tags.split(',').map((t) => t.trim()).filter(Boolean),
    };
    try {
      if (editing) {
        await apiRequest(`/api/knowledge-base/${editing.id}`, { method: 'PUT', body: JSON.stringify(payload) });
        notify('success', 'Knowledge base entry updated.');
      } else {
        await apiRequest('/api/knowledge-base', { method: 'POST', body: JSON.stringify(payload) });
        notify('success', 'Knowledge base entry added.');
      }
      setShowModal(false);
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Save failed.');
    }
  };

  const handleDelete = async (id: number) => {
    if (!window.confirm('Delete this knowledge base entry?')) return;
    try {
      await apiRequest(`/api/knowledge-base/${id}`, { method: 'DELETE' });
      notify('success', 'Entry deleted.');
      load();
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Delete failed.');
    }
  };

  const runRagTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!ragQuery.trim()) return;
    try {
      const res = await apiRequest<{ matches: typeof ragMatches }>(`/api/knowledge-base/retrieve?q=${encodeURIComponent(ragQuery)}`);
      setRagMatches(res.matches);
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Search failed.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Verified Knowledge Base</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Alex strictly answers ONLY from active entries below. Add exact course fees, timings, or promotions here anytime.
          </p>
        </div>
        <button onClick={openCreate} className="btn-primary">
          <Plus className="w-4 h-4" /> Add Entry
        </button>
      </div>

      {/* Live RAG Retrieval Tester */}
      <div className="card p-4 space-y-3">
        <form onSubmit={runRagTest} className="flex flex-wrap gap-2">
          <div className="relative flex-1 min-w-[240px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              className="input pl-9"
              placeholder="Test what Alex retrieves for a customer question (e.g., 'Python syllabus' or 'address in Tanuku')..."
              value={ragQuery}
              onChange={(e) => setRagQuery(e.target.value)}
            />
          </div>
          <button type="submit" className="btn-primary">Test Retrieval</button>
        </form>
        {ragMatches.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {ragMatches.map((m) => (
              <div key={m.id} className="p-3 rounded-lg bg-indigo-50/60 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 text-xs">
                <div className="flex justify-between font-semibold mb-1">
                  <span>{m.title}</span>
                  <span className="text-indigo-600">Score: {m.score}</span>
                </div>
                <p className="text-slate-600 dark:text-slate-300">{m.content}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Category Filter */}
      <div className="flex flex-wrap gap-2">
        <button
          onClick={() => setCategoryFilter('')}
          className={`px-3 py-1.5 rounded-lg text-xs font-medium ${!categoryFilter ? 'bg-indigo-600 text-white' : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800'}`}
        >
          All ({items.length})
        </button>
        {KB_CATEGORIES.map((cat) => (
          <button
            key={cat}
            onClick={() => setCategoryFilter(cat)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium capitalize ${categoryFilter === cat ? 'bg-indigo-600 text-white' : 'bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800'}`}
          >
            {cat.replace('_', ' ')}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingState message="Loading knowledge base..." />
      ) : error ? (
        <ErrorBanner message={error} onRetry={load} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {items.map((item) => (
            <div key={item.id} className="card p-4 flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="text-[11px] uppercase font-semibold tracking-wide text-indigo-600 dark:text-indigo-400">
                      {item.category.replace('_', ' ')} • {item.language}
                    </span>
                    <h3 className="text-sm font-semibold text-slate-900 dark:text-white mt-0.5">{item.title}</h3>
                  </div>
                  <div className="flex items-center gap-1">
                    <button onClick={() => openEdit(item)} className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800"><Edit3 className="w-4 h-4 text-slate-500" /></button>
                    <button onClick={() => handleDelete(item.id)} className="p-1.5 rounded hover:bg-rose-50 dark:hover:bg-rose-950"><Trash2 className="w-4 h-4 text-slate-400 hover:text-rose-600" /></button>
                  </div>
                </div>
                <p className="text-sm text-slate-600 dark:text-slate-300 mt-2 whitespace-pre-wrap">{item.content}</p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {item.tags.map((t) => (
                  <span key={t} className="text-[11px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">#{t}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={showModal} title={editing ? 'Edit Knowledge Base Entry' : 'Add Knowledge Base Entry'} onClose={() => setShowModal(false)}>
        <form onSubmit={handleSave} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Category</label>
              <select className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {KB_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Language</label>
              <select className="input" value={form.language} onChange={(e) => setForm({ ...form, language: e.target.value })}>
                <option value="English">English</option>
                <option value="Telugu">Telugu</option>
                <option value="Telugu-English">Telugu-English</option>
                <option value="Hindi">Hindi</option>
              </select>
            </div>
          </div>
          <div>
            <label className="label">Title *</label>
            <input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g., Python Batch Timings & Fees" />
          </div>
          <div>
            <label className="label">Verified Content *</label>
            <textarea className="input" required rows={4} value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} />
          </div>
          <div>
            <label className="label">Keywords / Tags (comma-separated)</label>
            <input className="input" value={form.tags} onChange={(e) => setForm({ ...form, tags: e.target.value })} placeholder="python, fees, timings, morning batch" />
          </div>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
            Active for Alex AI retrieval
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowModal(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Save Entry</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
