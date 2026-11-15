// src/components/papers/PaperDetail.jsx
import React, { useState, useEffect } from 'react';
import PaperClaimsTab from './PaperClaimsTab';
import PaperAnnotationsTab from './PaperAnnotationTab';
import PaperPartsTab from './PaperPartsTab';
import PaperThemesTab from './PaperThemesTab';
import AuthorPanel from '../authors/AuthorPanel';
import apiClient from '../../api/client'

// A literary work has no claims; it carries themes instead.
const TABS = {
  scholarly:  ['Overview', 'Parts', 'Claims', 'Annotations'],
  literature: ['Overview', 'Parts', 'Themes', 'Annotations'],
};

export default function PaperDetail({ paper, onUpdate, hideAuthors = false }) {
  const [activeTab, setActiveTab] = useState('Overview');
  const [saving, setSaving]       = useState(false);
  const [form, setForm]           = useState({
    theoretical_framework: paper.theoretical_framework || '',
    discipline:            paper.discipline || [],
    rating:                paper.rating ?? null,
    is_digital:            paper.is_digital ?? false,
    is_print:              paper.is_print ?? false,
    pages_read: paper.pages_read ?? 0,
  });

  // Id of the author whose side panel is open (null = closed)
  const [activeAuthorId, setActiveAuthorId] = useState(null);
  const [savingKind, setSavingKind] = useState(false);

  const kind = paper.kind || 'scholarly';
  const isLiterature = kind === 'literature';
  const tabs = TABS[kind] || TABS.scholarly;

  useEffect(() => {
    setForm({
      theoretical_framework: paper.theoretical_framework || '',
      discipline:            paper.discipline || [],
      rating:                paper.rating ?? null,
      is_digital:            paper.is_digital ?? false,
      is_print:              paper.is_print ?? false,
      pages_read: paper.pages_read ?? 0,
    });
  }, [paper.paper_id]);

  // Close the author panel when a different paper is opened
  useEffect(() => {
    setActiveAuthorId(null);
  }, [paper.paper_id]);

  // Switching kind can remove the tab we were on (Claims ↔ Themes)
  useEffect(() => {
    if (!tabs.includes(activeTab)) setActiveTab('Overview');
  }, [kind]);

  const setField = (field, value) => setForm(f => ({ ...f, [field]: value }));

  const setKind = async (value) => {
    if (value === kind || savingKind) return;

    if (value === 'literature') {
      const ok = window.confirm(
        'Mark this as literature?\n\n' +
        'The AI-extracted claims, methods and variables will be removed ' +
        '(claims you wrote yourself are kept), and the work will be queued ' +
        'for re-enrichment as literature.'
      );
      if (!ok) return;
    }

    setSavingKind(true);
    try {
      const { data: updated } = await apiClient.patch(`/papers/${paper.paper_id}`, { kind: value });
      onUpdate(paper.paper_id, updated);
    } catch (err) {
      console.error(err);
      alert('Could not change the kind of this work.');
    } finally {
      setSavingKind(false);
    }
  };

  const save = async () => {
    setSaving(true);
    try {
      const { data: updated } = await apiClient.patch(`/papers/${paper.paper_id}`, form);
      onUpdate(paper.paper_id, updated);
    } catch (err) {
      console.error(err);
    } finally {
      setSaving(false);
    }
  };

  const authorsList = paper.authors || [];

  return (
    <div style={{ padding: '16px 20px' }}>
      {/* Full Title + kind toggle */}
      <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, marginBottom: 4 }}>
        <h3 style={{ margin: 0, fontSize: 16, fontWeight: 700, color: 'var(--text-main)', lineHeight: 1.4 }}>
          {paper.title}
        </h3>

        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexShrink: 0 }}>
          {savingKind && <span style={{ fontSize: 11, color: 'var(--text-muted)' }}>Saving…</span>}
          {[
            { value: 'scholarly',  label: 'Scholarly',  title: 'Argues: claims, framework, discipline' },
            { value: 'literature', label: 'Literature', title: 'Does not argue: synopsis and themes' },
          ].map(opt => (
            <button
              key={opt.value}
              type="button"
              title={opt.title}
              disabled={savingKind}
              onClick={() => setKind(opt.value)}
              style={{
                padding: '3px 12px', fontSize: 11, fontWeight: 600,
                borderRadius: 999, cursor: savingKind ? 'wait' : 'pointer',
                fontFamily: 'inherit',
                border: '1px solid var(--border-color)',
                background: kind === opt.value ? 'var(--accent-blue)' : 'var(--bg-white)',
                color: kind === opt.value ? '#fff' : 'var(--text-muted)',
                transition: 'all 0.15s',
              }}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Tabs — the set depends on the kind of work */}
      <div style={{ display: 'flex', gap: 4, marginBottom: 16, flexWrap: 'wrap' }}>
        {tabs.map(tab => {
          const counts = {
            Parts:       paper.n_parts,
            Claims:      paper.n_claims,
            Annotations: paper.n_annotations,
          };
          const count = counts[tab];
          return (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              title={count != null ? `${count} ${tab.toLowerCase()}` : undefined}
              style={{
                padding: '5px 14px', fontSize: 13, borderRadius: 6,
                border: '1px solid var(--border-color)', cursor: 'pointer',
                background: activeTab === tab ? 'var(--accent-blue)' : 'var(--bg-white)',
                color:      activeTab === tab ? '#fff' : 'var(--text-muted)',
                fontWeight: activeTab === tab ? 600 : 400,
                transition: 'all 0.15s',
              }}
            >
              {tab}
              {count != null && (
                <span style={{
                  marginLeft: 6, fontSize: 11, fontWeight: 600,
                  opacity: count > 0 ? 0.9 : 0.55,
                }}>
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* ── OVERVIEW TAB ── */}
      {activeTab === 'Overview' && (
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 16 }}>

          {/* Left column */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>

            {/* Authors */}
            {!hideAuthors &&(
            <div>
              <label style={labelStyle}>Authors</label>
              {authorsList.length === 0 ? (
                <p style={{ fontSize: 13, color: 'var(--text-muted)', margin: 0 }}>No authors synced</p>
              ) : (
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 4 }}>
                  {authorsList.map(pa => {
                    const isActive = activeAuthorId === pa.author_id;
                    return (
                      <button
                        key={pa.author_id}
                        type="button"
                        onClick={() => setActiveAuthorId(isActive ? null : pa.author_id)}
                        title={`Show ${pa.full_name}`}
                        style={{
                          ...authorChipStyle,
                          cursor: 'pointer',
                          background: isActive ? 'var(--accent-bg)' : '#f1f5f9',
                          borderColor: isActive ? 'var(--accent-blue)' : 'var(--border-color)',
                          color: isActive ? 'var(--accent-blue)' : 'var(--text-main)',
                        }}
                      >
                        {pa.full_name}
                        {pa.institution && (
                          <span style={{ color: 'var(--text-muted)', marginLeft: 4 }}>· {pa.institution}</span>
                        )}
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Author side panel */}
              {activeAuthorId && (
                <AuthorPanel
                  authorId={activeAuthorId}
                  onClose={() => setActiveAuthorId(null)}
                />
              )}
            </div>
            )}

            {/* Publication info */}
            <div style={{ fontSize: 13, color: 'var(--text-muted)', lineHeight: 1.8 }}>
              {paper.zotero_key && <div><strong>Zotero Key:</strong> {paper.zotero_key}</div>}
              {paper.journal && <div><strong>Journal:</strong> {paper.journal}</div>}
              {paper.volume  && <div><strong>Volume:</strong> {paper.volume}{paper.issue ? `, Issue ${paper.issue}` : ''}</div>}
              {paper.pages   && <div><strong>Pages:</strong> {paper.pages}</div>}
              {paper.doi     && (
                <div>
                  <strong>DOI:</strong>{' '}
                  <a href={`https://doi.org/${paper.doi}`} target="_blank" rel="noreferrer"
                    style={{ color: 'var(--accent-blue)' }}>
                    {paper.doi}
                  </a>
                </div>
              )}
              {paper.url && (
                <div>
                  <strong>URL:</strong>{' '}
                  <a href={paper.url} target="_blank" rel="noreferrer"
                    style={{ color: 'var(--accent-blue)' }}>
                    Link ↗
                  </a>
                </div>
              )}
            </div>

            {/* Abstract (scholarly) / Synopsis (literature) */}
            {paper.abstract ? (
              <div>
                <label style={labelStyle}>{isLiterature ? 'Synopsis' : 'Abstract'}</label>
                <p style={{
                  fontSize: 13, color: 'var(--text-muted)', lineHeight: 1.6,
                  margin: '4px 0 0', maxHeight: 120, overflowY: 'auto',
                }}>
                  {paper.abstract}
                </p>
              </div>
            ) : isLiterature && (
              /* For a novel the synopsis is the main artifact, so say it is
                 missing rather than leaving the column blank. */
              <div>
                <label style={labelStyle}>Synopsis</label>
                <p style={{ fontSize: 13, color: 'var(--text-muted)', margin: '4px 0 0', lineHeight: 1.6 }}>
                  No synopsis yet — run AI enrichment to generate one from your annotations.
                </p>
              </div>
            )}
          </div>

          {/* Right column — editable fields */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>

            {/* Rating */}
            <div>
              <label style={labelStyle}>Rating</label>
              <div style={{ display: 'flex', gap: 4, marginTop: 4 }}>
                {[1, 2, 3, 4, 5].map(star => (
                  <button
                    key={star}
                    onClick={() => setField('rating', form.rating === star ? null : star)}
                    style={{
                      fontSize: 22,
                      background: 'none',
                      border: 'none',
                      cursor: 'pointer',
                      color: form.rating >= star ? '#f59e0b' : '#d1d5db',
                      padding: '0 2px',
                      lineHeight: 1,
                      transition: 'color 0.1s',
                    }}
                    title={`${star} star${star > 1 ? 's' : ''}`}
                  >
                    ★
                  </button>
                ))}
                {form.rating && (
                  <span style={{ fontSize: 12, color: 'var(--text-muted)', alignSelf: 'center', marginLeft: 4 }}>
                    {form.rating}/5
                  </span>
                )}
              </div>
            </div>

            {/* Pages read */}
            <div>
              <label style={labelStyle}>Pages Read</label>
              <input
                type="number"
                min="0"
                className="form-input"
                value={form.pages_read ?? ''}
                onChange={e => setField('pages_read', e.target.value === '' ? null : parseInt(e.target.value))}
                placeholder="0"
                style={{ width: 100 }}
              />
            </div>

            {/* Format */}
            <div>
              <label style={labelStyle}>Format</label>
              <div style={{ display: 'flex', gap: 8, marginTop: 4 }}>
                {[
                  { field: 'is_digital', label: '💾 Digital (PDF)' },
                  { field: 'is_print',   label: '📖 Physical' },
                ].map(opt => (
                  <button
                    key={opt.field}
                    onClick={() => setField(opt.field, !form[opt.field])}
                    style={{
                      padding: '5px 14px', fontSize: 12, borderRadius: 999,
                      border: `1px solid ${form[opt.field] ? 'var(--accent-blue)' : 'var(--border-color)'}`,
                      background: form[opt.field] ? 'var(--accent-bg)' : 'transparent',
                      color: form[opt.field] ? 'var(--accent-blue)' : 'var(--text-muted)',
                      cursor: 'pointer', fontWeight: form[opt.field] ? 600 : 400,
                      transition: 'all 0.12s',
                    }}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {/* Theoretical Framework + Discipline only make sense for scholarly works */}
            {!isLiterature && (
            <>
            <div>
              <label style={labelStyle}>Theoretical Framework</label>
              <p style={{ fontSize: 13, color: 'var(--text-main)', margin: '4px 0 0', lineHeight: 1.6 }}>
                {paper.theoretical_framework || <span style={{ color: 'var(--text-muted)' }}>—</span>}
              </p>
            </div>

            {/* Discipline */}
            <div>
              <label style={labelStyle}>Discipline</label>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 4 }}>
                {form.discipline?.length > 0
                  ? form.discipline.map(d => (
                      <span key={d} style={tagToggleStyle(true)}>{d}</span>
                    ))
                  : <span style={{ fontSize: 13, color: 'var(--text-muted)' }}>—</span>
                }
              </div>
            </div>
            </>
            )}

            {/* Save */}
            <button
              className="action-btn action-btn--solid"
              onClick={save}
              disabled={saving}
              style={{ alignSelf: 'flex-start', marginTop: 4 }}
            >
              {saving ? 'Saving…' : 'Save changes'}
            </button>
          </div>
        </div>
      )}

      {/* ── CLAIMS TAB (scholarly) ── */}
      {activeTab === 'Claims' && (
        <PaperClaimsTab paperId={paper.paper_id} />
      )}

      {/* ── THEMES TAB (literature) ── */}
      {activeTab === 'Themes' && (
        <PaperThemesTab paperId={paper.paper_id} />
      )}

      {/* ── ANNOTATIONS TAB ── */}
      {activeTab === 'Annotations' && (
        <PaperAnnotationsTab paperId={paper.paper_id} />
      )}

      {/* ── PARTS TAB ── */}
      {activeTab === 'Parts' && (
        <PaperPartsTab paperId={paper.paper_id} />
      )}
    </div>
  );
}

// ── Local style helpers ──
const labelStyle = {
  display: 'block',
  fontSize: 12,
  fontWeight: 600,
  color: 'var(--text-muted)',
  textTransform: 'uppercase',
  letterSpacing: '0.05em',
  marginBottom: 4,
};

const authorChipStyle = {
  fontFamily: 'inherit',
  fontSize: 12,
  padding: '3px 10px',
  borderRadius: 999,
  background: '#f1f5f9',
  color: 'var(--text-main)',
  border: '1px solid var(--border-color)',
};

const tagToggleStyle = (active) => ({
  fontSize: 12,
  padding: '3px 10px',
  borderRadius: 999,
  border: `1px solid ${active ? 'var(--accent-blue)' : 'var(--border-color)'}`,
  background: active ? 'var(--accent-bg)' : 'transparent',
  color:      active ? 'var(--accent-blue)' : 'var(--text-muted)',
  cursor: 'pointer',
  transition: 'all 0.12s',
});