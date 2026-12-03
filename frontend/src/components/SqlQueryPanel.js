import React, { useState } from 'react';
import axios from 'axios';
import { useToast } from './Toast';
import { API_BASE } from '../config';

const STORAGE_PREFIX = 'sql_queries_';

const Label = ({ children }) => (
  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">{children}</label>
);

const Input = (props) => (
  <input
    {...props}
    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm placeholder-gray-400 dark:placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 transition"
  />
);

/**
 * SqlQueryPanel — reusable SQL query runner for any role.
 * Props:
 *   role: string — used as localStorage key prefix (e.g. 'admin', 'instructor')
 */
const SqlQueryPanel = ({ role = 'user' }) => {
  const { showToast } = useToast();
  const STORAGE_KEY = `${STORAGE_PREFIX}${role}`;

  const [savedQueries, setSavedQueries] = useState(() => {
    try { return JSON.parse(localStorage.getItem(STORAGE_KEY) || '[]'); }
    catch { return []; }
  });
  const [activeQuery, setActiveQuery] = useState(null);
  const [form, setForm]               = useState({ name: '', description: '', sql: '' });
  const [result, setResult]           = useState(null);
  const [error, setError]             = useState(null);
  const [running, setRunning]         = useState(false);

  const persist = (list) => {
    setSavedQueries(list);
    localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
  };

  const handleNew = () => {
    setActiveQuery(null);
    setForm({ name: '', description: '', sql: '' });
    setResult(null);
    setError(null);
  };

  const handleSelect = (q) => {
    setActiveQuery(q);
    setForm({ name: q.name, description: q.description, sql: q.sql });
    setResult(null);
    setError(null);
  };

  const handleDelete = (id, e) => {
    e.stopPropagation();
    persist(savedQueries.filter(q => q.id !== id));
    if (activeQuery?.id === id) handleNew();
  };

  const handleRun = async () => {
    if (!form.sql.trim()) { showToast('Enter a SQL query first.', 'error'); return; }
    setRunning(true);
    setResult(null);
    setError(null);
    try {
      const res = await axios.post(`${API_BASE}/api/tools/run-query`, { sql: form.sql });
      setResult(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || 'Query failed.');
    } finally {
      setRunning(false);
    }
  };

  const handleSave = () => {
    if (!form.name.trim()) { showToast('Give this query a name first.', 'error'); return; }
    if (!form.sql.trim())  { showToast('Query cannot be empty.', 'error'); return; }
    if (activeQuery) {
      const updated = savedQueries.map(q => q.id === activeQuery.id ? { ...q, ...form } : q);
      persist(updated);
      setActiveQuery({ ...activeQuery, ...form });
      showToast('Query updated.', 'success');
    } else {
      const newQ = { id: Date.now(), ...form };
      persist([...savedQueries, newQ]);
      setActiveQuery(newQ);
      showToast('Query saved!', 'success');
    }
  };

  return (
    <div className="flex flex-col lg:flex-row gap-6">

      {/* ── Left: saved queries ── */}
      <div className="w-full lg:w-64 flex-shrink-0">
        <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden">
          <div className="px-4 py-3 bg-indigo-600 text-white font-semibold text-sm flex items-center justify-between">
            <span>Saved Queries</span>
            <span className="text-xs bg-indigo-500 px-2 py-0.5 rounded-full">{savedQueries.length}</span>
          </div>

          {/* New Query button */}
          <button
            onClick={handleNew}
            className={`w-full flex items-center gap-2 px-4 py-3 text-sm font-semibold transition border-b border-gray-100 dark:border-gray-700
              ${!activeQuery
                ? 'bg-indigo-50 dark:bg-indigo-900/20 text-indigo-700 dark:text-indigo-300'
                : 'text-gray-700 dark:text-gray-300 hover:bg-gray-50 dark:hover:bg-gray-700/50'}`}
          >
            <span className="text-base">＋</span> New Query
          </button>

          {savedQueries.length === 0
            ? <p className="p-4 text-xs text-gray-400 dark:text-gray-500 italic">No saved queries yet.</p>
            : (
              <ul className="divide-y divide-gray-100 dark:divide-gray-700 max-h-[60vh] overflow-y-auto">
                {savedQueries.map(q => (
                  <li
                    key={q.id}
                    onClick={() => handleSelect(q)}
                    className={`flex items-start justify-between p-3 cursor-pointer transition group
                      ${activeQuery?.id === q.id
                        ? 'bg-indigo-50 dark:bg-indigo-900/20 border-l-4 border-indigo-600'
                        : 'hover:bg-gray-50 dark:hover:bg-gray-700/50'}`}
                  >
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-gray-900 dark:text-white truncate">{q.name}</p>
                      {q.description && (
                        <p className="text-xs text-gray-400 dark:text-gray-500 truncate mt-0.5">{q.description}</p>
                      )}
                    </div>
                    <button
                      onClick={(e) => handleDelete(q.id, e)}
                      className="ml-2 text-gray-300 dark:text-gray-600 hover:text-red-500 dark:hover:text-red-400 transition opacity-0 group-hover:opacity-100 flex-shrink-0 text-xl leading-none"
                      title="Delete query"
                    >×</button>
                  </li>
                ))}
              </ul>
            )
          }
        </div>
      </div>

      {/* ── Right: editor + results ── */}
      <div className="flex-1 space-y-4">

        {/* Editor */}
        <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">
          <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/50 flex items-center justify-between">
            <div>
              <h2 className="font-bold text-gray-900 dark:text-white">
                {activeQuery ? `✏️ ${activeQuery.name}` : '＋ New Query'}
              </h2>
              <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                Write SQL · Run to preview · Save to keep
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={handleRun}
                disabled={running}
                className="px-4 py-2 rounded-lg bg-green-600 hover:bg-green-700 text-white text-sm font-semibold transition disabled:opacity-50 flex items-center gap-2"
              >
                {running ? (
                  <>
                    <svg className="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                    </svg>
                    Running...
                  </>
                ) : '▶ Run'}
              </button>
              <button
                onClick={handleSave}
                className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition"
              >
                💾 Save
              </button>
            </div>
          </div>

          <div className="p-6 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <Label>Query Name</Label>
                <Input
                  placeholder="e.g. All enrolled students"
                  value={form.name}
                  onChange={e => setForm(f => ({ ...f, name: e.target.value }))}
                />
              </div>
              <div>
                <Label>Description</Label>
                <Input
                  placeholder="e.g. Lists all students with their section and group"
                  value={form.description}
                  onChange={e => setForm(f => ({ ...f, description: e.target.value }))}
                />
              </div>
            </div>

            <div>
              <Label>SQL Query</Label>
              <textarea
                rows={8}
                placeholder="e.g. SELECT * FROM student WHERE branch = 'CSE';"
                className="w-full px-3 py-3 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white placeholder-gray-400 dark:placeholder-gray-500 font-mono text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 resize-y"
                value={form.sql}
                onChange={e => setForm(f => ({ ...f, sql: e.target.value }))}
                onKeyDown={e => {
                  if (e.key === 'Tab') {
                    e.preventDefault();
                    const s = e.target.selectionStart;
                    const val = form.sql;
                    setForm(f => ({ ...f, sql: val.substring(0, s) + '  ' + val.substring(s) }));
                  }
                  if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                    e.preventDefault();
                    handleRun();
                  }
                }}
                spellCheck={false}
              />
              <p className="text-xs text-gray-400 dark:text-gray-500 mt-1">
                <kbd className="px-1 py-0.5 rounded bg-gray-100 dark:bg-gray-700 text-xs">Ctrl+Enter</kbd> to run ·{' '}
                <kbd className="px-1 py-0.5 rounded bg-gray-100 dark:bg-gray-700 text-xs">Tab</kbd> to indent
              </p>
            </div>
          </div>
        </div>

        {/* Results */}
        {(result || error) && (
          <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">
            <div className={`px-6 py-3 border-b font-semibold text-sm flex items-center justify-between
              ${error
                ? 'bg-red-50 dark:bg-red-900/20 border-red-200 dark:border-red-800 text-red-800 dark:text-red-200'
                : 'bg-green-50 dark:bg-green-900/20 border-green-200 dark:border-green-800 text-green-800 dark:text-green-200'
              }`}>
              <span>
                {error ? '✗ Query Error' : `✓ Results${result?.row_count != null ? ` — ${result.row_count} row(s)` : ''}`}
              </span>
              <button onClick={() => { setResult(null); setError(null); }} className="text-gray-400 hover:text-gray-600 text-xl leading-none">×</button>
            </div>

            {error ? (
              <div className="p-6">
                <pre className="text-sm text-red-600 dark:text-red-400 font-mono whitespace-pre-wrap">{error}</pre>
              </div>
            ) : result?.type === 'write' ? (
              <div className="p-6">
                <p className="text-sm text-green-700 dark:text-green-300 font-medium">{result.message}</p>
              </div>
            ) : result?.rows?.length === 0 ? (
              <div className="p-6 text-center text-gray-500 dark:text-gray-400 italic text-sm">Query returned 0 rows.</div>
            ) : (
              <div className="overflow-x-auto max-h-96 overflow-y-auto">
                <table className="min-w-full text-sm">
                  <thead className="sticky top-0">
                    <tr className="bg-gray-50 dark:bg-gray-700/80 border-b border-gray-200 dark:border-gray-600">
                      {result.columns.map(col => (
                        <th key={col} className="px-4 py-2.5 text-left text-xs font-semibold text-gray-600 dark:text-gray-300 uppercase tracking-wider whitespace-nowrap">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                    {result.rows.map((row, i) => (
                      <tr key={i} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition">
                        {result.columns.map(col => (
                          <td key={col} className="px-4 py-2.5 text-gray-700 dark:text-gray-300 whitespace-nowrap max-w-xs truncate" title={String(row[col] ?? '')}>
                            {row[col] === null
                              ? <span className="text-gray-400 italic text-xs">NULL</span>
                              : String(row[col])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

      </div>
    </div>
  );
};

export default SqlQueryPanel;
