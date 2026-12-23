import React, { useMemo, useState } from 'react';

export interface MultiSubjectOption {
  id: string;
  name: string;
}

interface MultiSubjectSelectorProps {
  id?: string;
  label?: string;
  subjects: MultiSubjectOption[];
  selectedIds: string[];
  primaryId: string;
  onChange: (nextIds: string[], nextPrimaryId: string) => void;
  disabled?: boolean;
  error?: string | null;
  helperText?: string;
}

export const MultiSubjectSelector: React.FC<MultiSubjectSelectorProps> = ({
  id = 'sup-multi-subjects',
  label = 'Academic Subjects',
  subjects,
  selectedIds,
  primaryId,
  onChange,
  disabled = false,
  error = null,
  helperText = 'Select one or more subjects. Optionally mark one as Primary for backward-compatible display.',
}) => {
  const [search, setSearch] = useState('');

  const subjectMap = useMemo(() => {
    const map = new Map<string, MultiSubjectOption>();
    subjects.forEach((s) => map.set(s.id, s));
    return map;
  }, [subjects]);

  const dedupedSelectedIds = useMemo(
    () => Array.from(new Set(selectedIds.filter(Boolean))),
    [selectedIds]
  );

  const filteredSubjects = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return subjects;
    return subjects.filter((s) => s.name.toLowerCase().includes(q));
  }, [subjects, search]);

  const toggleSubject = (subjectId: string) => {
    if (disabled) return;
    if (dedupedSelectedIds.includes(subjectId)) {
      const nextIds = dedupedSelectedIds.filter((x) => x !== subjectId);
      const nextPrimary = primaryId === subjectId ? '' : primaryId;
      onChange(nextIds, nextPrimary);
    } else {
      const nextIds = [...dedupedSelectedIds, subjectId];
      // If no primary is set yet and this is the first subject, set it as primary
      const nextPrimary = !primaryId && nextIds.length === 1 ? subjectId : primaryId;
      onChange(nextIds, nextPrimary);
    }
  };

  const setPrimary = (subjectId: string) => {
    if (disabled) return;
    if (!dedupedSelectedIds.includes(subjectId)) return;
    onChange(dedupedSelectedIds, primaryId === subjectId ? '' : subjectId);
  };

  const needsPrimaryPrompt = dedupedSelectedIds.length > 0 && !primaryId;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={`${id}-search`} className="text-sm font-medium text-slate-800">
          {label}
        </label>
        <span className="text-xs text-slate-500">
          {dedupedSelectedIds.length} selected
        </span>
      </div>

      {/* Selected chips */}
      {dedupedSelectedIds.length > 0 && (
        <div className="flex flex-wrap gap-1.5" aria-label="Selected subjects">
          {dedupedSelectedIds.map((sid) => {
            const opt = subjectMap.get(sid);
            const isPrimary = primaryId === sid;
            return (
              <span
                key={sid}
                className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${
                  isPrimary
                    ? 'border-indigo-300 bg-indigo-50 text-indigo-900'
                    : 'border-slate-200 bg-slate-100 text-slate-800'
                }`}
              >
                <span>{opt?.name || sid}</span>
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() => setPrimary(sid)}
                  title={isPrimary ? 'Clear primary subject' : 'Set as primary subject'}
                  className={`rounded px-1 text-[10px] font-semibold transition ${
                    isPrimary
                      ? 'bg-indigo-600 text-white'
                      : 'bg-white text-slate-600 hover:bg-indigo-100 hover:text-indigo-800'
                  }`}
                >
                  {isPrimary ? 'Primary' : 'Make Primary'}
                </button>
                <button
                  type="button"
                  disabled={disabled}
                  aria-label={`Remove ${opt?.name || sid}`}
                  onClick={() => toggleSubject(sid)}
                  className="ml-0.5 text-slate-500 hover:text-rose-700 font-bold"
                >
                  ×
                </button>
              </span>
            );
          })}
        </div>
      )}

      {/* Search input */}
      <input
        id={`${id}-search`}
        type="text"
        disabled={disabled}
        className="phd-input w-full"
        placeholder="Search subjects to add or remove..."
        value={search}
        onChange={(e) => setSearch(e.target.value)}
      />

      {/* Scrollable checkbox list */}
      <div
        id={id}
        role="group"
        aria-label={label}
        className="max-h-40 overflow-y-auto rounded-md border border-slate-200 bg-white divide-y divide-slate-100"
      >
        {filteredSubjects.length === 0 ? (
          <div className="px-3 py-2 text-xs text-slate-500">No matching subjects found.</div>
        ) : (
          filteredSubjects.map((s) => {
            const checked = dedupedSelectedIds.includes(s.id);
            return (
              <label
                key={s.id}
                className="flex items-center justify-between gap-2 px-3 py-1.5 text-xs hover:bg-slate-50 cursor-pointer"
              >
                <span className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    disabled={disabled}
                    checked={checked}
                    onChange={() => toggleSubject(s.id)}
                  />
                  <span className={checked ? 'font-semibold text-slate-900' : 'text-slate-700'}>
                    {s.name}
                  </span>
                </span>
                {checked && primaryId === s.id && (
                  <span className="text-[10px] font-semibold text-indigo-700">Primary</span>
                )}
              </label>
            );
          })
        )}
      </div>

      {needsPrimaryPrompt && (
        <p className="text-xs text-amber-700">
          No primary subject selected. Click &ldquo;Make Primary&rdquo; on a subject chip if a primary subject is desired.
        </p>
      )}
      {error && (
        <p className="text-xs text-rose-700 font-medium" role="alert">
          {error}
        </p>
      )}
      {helperText && !error && <p className="text-[11px] text-slate-500">{helperText}</p>}
    </div>
  );
};
