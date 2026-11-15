// src/components/papers/PaperThemesTab.jsx
//
// Themes of a literary work. A novel does not make claims, so this replaces the
// Claims tab for works whose kind is 'literature'. Themes are concepts linked
// with role='theme', so they share the vocabulary of scholarly concepts.

import React, { useState, useEffect } from 'react';
import apiClient from '../../api/client';

const EMPTY_FORM = { name: '', definition: '', context_note: '' };

export default function PaperThemesTab({ paperId }) {
  const [themes, setThemes]       = useState([]);
  const [loading, setLoading]     = useState(true);
  const [loadError, setLoadError] = useState('');
  const [showForm, setShowForm]   = useState(false);
  const [form, setForm]           = useState(EMPTY_FORM);
  const [saving, setSaving]       = useState(false);
  const [error, setError]         = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [editingId, setEditingId] = useState(null);
  const [editForm, setEditForm]   = useState(EMPTY_FORM);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError('');

    apiClient.get(`/papers/${paperId}/concepts`, { params: { role: 'theme' } })
      .then(({ data }) => { if (!cancelled) setThemes(data); })
      .catch((err) => {
        if (cancelled) return;
        const status = err.response?.status;
        setLoadError(
          err.response?.data?.detail
            ? `Could not load themes (HTTP ${status}): ${err.response.data.detail}`
            : `Could not load themes: ${err.message}`
        );
        setThemes([]);
      })
      .finally(() => { if (!cancelled) setLoading(false); });

    return () => { cancelled = true; };
  }, [paperId, reloadKey]);

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    if (!form.name.trim()) { setError('A theme needs a name.'); return; }

    setSaving(true);
    try {
      const { data: created } = await apiClient.post(`/papers/${paperId}/concepts`, {
        name: form.name.trim(),
        definition: form.definition || null,
        context_note: form.context_note || null,
        role: 'theme',
      });
      setThemes(prev => [...prev.filter(t => t.concept_id !== created.concept_id), created]);
      setForm(EMPTY_FORM);
      setShowForm(false);
    } catch {
      setError('Could not save the theme.');
    } finally {
      setSaving(false);
    }
  };

  const saveEdit = async (conceptId) => {
    try {
      const { data: updated } = await apiClient.patch(
        `/papers/${paperId}/concepts/${conceptId}`,
        { name: editForm.name, definition: editForm.definition || null, context_note: editForm.context_note || null },
      );
      setThemes(prev => prev.map(t => t.concept_id === conceptId ? updated : t));
      setEditingId(null);
    } catch {
      setError('Could not update the theme.');
    }
  };

  const remove = async (conceptId) => {
    if (!window.confirm('Remove this theme from the work?')) return;
    try {
      await apiClient.delete(`/papers/${paperId}/concepts/${conceptId}`);
      setThemes(prev => prev.filter(t => t.concept_id !== conceptId));
    } catch {
      alert('Could not remove the theme.');
    }
  };

  if (loading) return <p style={{ fontSize: 13, color: 'var(--text-muted)' }}>Loading themes…</p>;

  return (
    <div>
      {loadError && (
        <div style={{
          display: 'flex', alignItems: 'center', gap: 10,
          background: '#fee2e2', border: '1px solid #fca5a5', color: '#991b1b',
          borderRadius: 8, padding: '10px 14px', marginBottom: 14, fontSize: 13,
        }}>
          <span>⚠</span>
          <span style={{ flex: 1 }}>{loadError}</span>
          <button className="action-btn" onClick={() => setReloadKey(k => k + 1)}
            style={{ borderColor: '#fca5a5', color: '#991b1b' }}>Retry</button>
        </div>
      )}

      {/* Toolbar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>
          {themes.length} theme{themes.length !== 1 ? 's' : ''}
        </span>
        <button className="add-btn" onClick={() => setShowForm(v => !v)}>
          {showForm ? '✕ Cancel' : '+ Add theme'}
        </button>
      </div>

      {/* Add form */}
      {showForm && (
        <form onSubmit={submit} style={{
          background: 'var(--bg-white)', border: '1px solid var(--border-color)',
          borderRadius: 8, padding: 16, marginBottom: 16,
          display: 'flex', flexDirection: 'column', gap: 10,
        }}>
          {error && <p style={{ color: 'var(--danger)', fontSize: 13, margin: 0 }}>{error}</p>}

          <div>
            <label style={smallLabel}>Theme *</label>
            <input className="form-input" value={form.name}
              onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
              placeholder="e.g. state abandonment" />
          </div>
          <div>
            <label style={smallLabel}>What it means in this work</label>
            <input className="form-input" value={form.definition}
              onChange={e => setForm(f => ({ ...f, definition: e.target.value }))}
              placeholder="One sentence…" />
          </div>
          <div>
            <label style={smallLabel}>Where it appears</label>
            <input className="form-input" value={form.context_note}
              onChange={e => setForm(f => ({ ...f, context_note: e.target.value }))}
              placeholder="Scene, passage, recurring image…" />
          </div>

          <button type="submit" className="action-btn action-btn--solid"
            disabled={saving} style={{ alignSelf: 'flex-start' }}>
            {saving ? 'Saving…' : 'Save theme'}
          </button>
        </form>
      )}

      {/* List */}
      {themes.length === 0 ? (
        loadError ? null : (
          <div className="empty-state" style={{ lineHeight: 1.6 }}>
            <div style={{ marginBottom: 4 }}>No themes recorded for this work yet.</div>
            <div style={{ fontSize: 12 }}>
              Themes are produced by the AI enrichment of literary works, from your annotations.
              You can also add one with <strong>+ Add theme</strong>.
            </div>
          </div>
        )
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {themes.map(t => (
            <div key={t.concept_id} style={{
              border: '1px solid var(--border-color)', borderRadius: 8,
              padding: '12px 14px', background: 'var(--bg-white)',
            }}>
              {editingId === t.concept_id ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  <input className="form-input" value={editForm.name}
                    onChange={e => setEditForm(f => ({ ...f, name: e.target.value }))} placeholder="Theme" />
                  <input className="form-input" value={editForm.definition}
                    onChange={e => setEditForm(f => ({ ...f, definition: e.target.value }))} placeholder="Meaning in this work" />
                  <input className="form-input" value={editForm.context_note}
                    onChange={e => setEditForm(f => ({ ...f, context_note: e.target.value }))} placeholder="Where it appears" />
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button className="action-btn action-btn--solid" onClick={() => saveEdit(t.concept_id)}>Save</button>
                    <button className="action-btn" onClick={() => setEditingId(null)}>Cancel</button>
                  </div>
                </div>
              ) : (
                <>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                    <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-main)' }}>{t.name}</span>
                    <div style={{ marginLeft: 'auto', display: 'flex', gap: 6 }}>
                      <button className="action-btn" title="Edit"
                        onClick={() => { setEditingId(t.concept_id); setEditForm({ name: t.name, definition: t.definition || '', context_note: t.context_note || '' }); }}>
                        ✏️
                      </button>
                      <button className="action-btn" title="Remove from this work"
                        onClick={() => remove(t.concept_id)}
                        style={{ borderColor: '#fca5a5', color: 'var(--danger)' }}>
                        ✕
                      </button>
                    </div>
                  </div>
                  {t.definition && (
                    <p style={{ margin: '6px 0 0', fontSize: 13, color: 'var(--text-main)', lineHeight: 1.5 }}>
                      {t.definition}
                    </p>
                  )}
                  {t.context_note && (
                    <p style={{ margin: '4px 0 0', fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.5 }}>
                      {t.context_note}
                    </p>
                  )}
                </>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

const smallLabel = {
  display: 'block', fontSize: 11, fontWeight: 600,
  color: 'var(--text-muted)', textTransform: 'uppercase',
  letterSpacing: '0.04em', marginBottom: 3,
};
