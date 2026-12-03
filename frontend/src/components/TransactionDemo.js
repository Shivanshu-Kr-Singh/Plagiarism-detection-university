import React, { useState, useEffect, useRef, useCallback } from 'react';
import axios from 'axios';
import { API_BASE } from '../config';

const API = `${API_BASE}/api/ta`;

// ── Console ──────────────────────────────────────────────────────────────────
const COLORS = {
  info:    '#60a5fa',
  success: '#34d399',
  error:   '#f87171',
  warn:    '#fbbf24',
  system:  '#6b7280',
  lock:    '#a78bfa',
};

function useLog() {
  const [entries, setEntries] = useState([]);
  const add = useCallback((msg, type = 'info') => {
    const time = new Date().toLocaleTimeString('en-US', { hour12: false });
    setEntries(prev => [...prev.slice(-99), { time, msg, type, id: Date.now() + Math.random() }]);
  }, []);
  const clear = useCallback(() => setEntries([]), []);
  return { entries, add, clear };
}

// ── Submission table ──────────────────────────────────────────────────────────
const SubTable = ({ submissions, selectedId, onSelect, lockedIds }) => (
  <div className="overflow-auto rounded-lg border border-gray-700 max-h-52">
    <table className="min-w-full text-xs">
      <thead>
        <tr className="bg-gray-800 border-b border-gray-700 sticky top-0">
          {['#', 'Student', 'Roll', 'Score', 'Status'].map(h => (
            <th key={h} className="px-3 py-2 text-left font-semibold text-gray-400 uppercase tracking-wider">{h}</th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-gray-800">
        {submissions.map(s => {
          const locked = lockedIds.includes(s.submission_id);
          const selected = selectedId === s.submission_id;
          return (
            <tr
              key={s.submission_id}
              onClick={() => onSelect(s.submission_id)}
              className={`cursor-pointer transition ${
                selected ? 'bg-indigo-900/50 border-l-2 border-indigo-400' :
                locked   ? 'bg-red-900/20' :
                           'hover:bg-gray-700/40'
              }`}
            >
              <td className="px-3 py-2 text-gray-300">#{s.submission_id}</td>
              <td className="px-3 py-2 text-white font-medium">{s.student_name}</td>
              <td className="px-3 py-2 text-gray-400">{s.roll_number}</td>
              <td className="px-3 py-2">
                {s.score !== null && s.score !== undefined
                  ? <span className="px-1.5 py-0.5 rounded bg-green-900/40 text-green-300">{s.score}</span>
                  : <span className="text-gray-500 italic">—</span>}
              </td>
              <td className="px-3 py-2">
                {locked
                  ? <span className="px-1.5 py-0.5 rounded bg-red-900/40 text-red-300 animate-pulse">🔒 Locked</span>
                  : <span className="px-1.5 py-0.5 rounded bg-gray-700 text-gray-400">Free</span>}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  </div>
);

// ── Main ──────────────────────────────────────────────────────────────────────
const TransactionDemo = ({ assignmentId }) => {
  const { entries: log, add, clear } = useLog();
  const logRef = useRef(null);

  const [submissions, setSubmissions] = useState([]);
  const [lockedIds, setLockedIds]     = useState([]);
  const [loading, setLoading]         = useState(false);

  // Session A
  const [aSelected, setASelected] = useState(null);
  const [aScore, setAScore]       = useState('');
  const [aLocked, setALocked]     = useState(false);
  const [aMaxScore, setAMaxScore] = useState(null); // max score for locked submission
  const [aBusy, setABusy]         = useState(false);

  // Session B
  const [bSelected, setBSelected] = useState(null);
  const [bScore, setBScore]       = useState('');
  const [bBusy, setBBusy]         = useState(false);

  // Auto-scroll log
  useEffect(() => {
    logRef.current?.scrollTo({ top: logRef.current.scrollHeight, behavior: 'smooth' });
  }, [log]);

  const refreshAll = useCallback(async () => {
    if (!assignmentId) return;
    try {
      const [subRes, lockRes] = await Promise.all([
        axios.get(`${API}/txn/submissions/${assignmentId}`),
        axios.get(`${API}/txn/active-locks`),
      ]);
      setSubmissions(subRes.data.submissions || []);
      setLockedIds((lockRes.data.active_locks || []).map(l => l.submission_id));
    } catch (_) {}
  }, [assignmentId]);

  useEffect(() => {
    if (!assignmentId) return;
    setLoading(true);
    add('Transaction Demo ready. Select a submission in each session panel.', 'system');
    add('Workflow: Session A acquires lock → Session B tries to conflict → Session A commits or rolls back.', 'system');
    refreshAll().finally(() => setLoading(false));
  }, [assignmentId]);

  // Poll locks every 1.5s
  useEffect(() => {
    const t = setInterval(async () => {
      try {
        const res = await axios.get(`${API}/txn/active-locks`);
        setLockedIds((res.data.active_locks || []).map(l => l.submission_id));
      } catch (_) {}
    }, 1500);
    return () => clearInterval(t);
  }, []);

  // ── Session A ──────────────────────────────────────────────────────────────
  const handleAcquire = async () => {
    if (!aSelected) return;
    setABusy(true);
    add(`[Session A] → START TRANSACTION; SELECT ... FOR UPDATE NOWAIT on #${aSelected}`, 'lock');
    try {
      const res = await axios.post(`${API}/txn/acquire-lock/${aSelected}`);
      setALocked(true);
      setAMaxScore(res.data.max_score ?? null);
      add(`[Session A] ← ${res.data.message}`, 'success');
      if (res.data.max_score != null)
        add(`[Session A] ← Max score for this assignment: ${res.data.max_score}`, 'system');
      await refreshAll();
    } catch (err) {
      add(`[Session A] ← ${err.response?.data?.detail || 'Lock failed.'}`, 'error');
    } finally { setABusy(false); }
  };

  const handleCommit = async () => {
    if (!aSelected || !aScore) return;
    setABusy(true);
    add(`[Session A] → Validating score=${aScore}${aMaxScore != null ? ` (max=${aMaxScore})` : ''}...`, 'info');
    add(`[Session A] → UPDATE submission SET score=${aScore} WHERE submission_id=${aSelected}; COMMIT;`, 'info');
    try {
      const res = await axios.post(`${API}/txn/commit/${aSelected}?score=${aScore}`);
      if (res.data.status === 'rolled_back') {
        // Auto-rollback happened
        setALocked(false);
        setAMaxScore(null);
        setAScore('');
        add(`[Session A] ← ${res.data.message}`, 'error');
        add(`[Session A] ← Lock automatically released. No changes saved.`, 'warn');
      } else {
        setALocked(false);
        setAMaxScore(null);
        setAScore('');
        add(`[Session A] ← ${res.data.message}`, 'success');
      }
      await refreshAll();
    } catch (err) {
      add(`[Session A] ← COMMIT failed: ${err.response?.data?.detail}`, 'error');
    } finally { setABusy(false); }
  };

  // ── Session B ──────────────────────────────────────────────────────────────
  const handleConflict = async () => {
    if (!bSelected) return;
    setBBusy(true);
    const score = bScore ? parseFloat(bScore) : 50;
    add(`[Session B] → START TRANSACTION; SELECT ... FOR UPDATE NOWAIT on #${bSelected}; UPDATE score=${score}; COMMIT;`, 'info');
    try {
      const res = await axios.post(`${API}/txn/conflict/${bSelected}?score=${score}`);
      add(`[Session B] ← ${res.data.message}`, 'success');
      await refreshAll();
    } catch (err) {
      const status = err.response?.status;
      const detail = err.response?.data?.detail || 'Failed.';
      if (status === 409) {
        add(`[Session B] ← HTTP 409 CONFLICT: ${detail}`, 'error');
        add(`[Session B] ← Transaction automatically ABORTED by MySQL (NOWAIT).`, 'error');
      } else {
        add(`[Session B] ← Error: ${detail}`, 'error');
      }
    } finally { setBBusy(false); }
  };

  if (!assignmentId) return (
    <div className="p-8 text-center text-gray-500 italic text-sm">
      Select an assignment from the sidebar to load submissions for the demo.
    </div>
  );

  return (
    <div className="space-y-4">

      {/* Header */}
      <div className="bg-gray-900 rounded-2xl border border-gray-700 px-6 py-4">
        <div className="flex items-center justify-between flex-wrap gap-3">
          <div>
            <h2 className="text-white font-bold text-lg">⚡ Transaction Conflict Demo — Task 6</h2>
            <p className="text-gray-400 text-xs mt-1">
              Two TA sessions grading simultaneously ·
              <code className="bg-gray-800 px-1 rounded mx-1">FOR UPDATE NOWAIT</code>
              row-level locking · COMMIT · ROLLBACK · HTTP 409 on conflict
            </p>
          </div>
          <div className="flex items-center gap-3">
            <span className={`text-xs px-3 py-1 rounded-full border font-semibold ${
              lockedIds.length > 0
                ? 'bg-red-900/30 text-red-300 border-red-700 animate-pulse'
                : 'bg-gray-800 text-gray-400 border-gray-700'
            }`}>
              🔒 Active Locks: {lockedIds.length}
            </span>
            <button onClick={refreshAll} className="text-xs px-3 py-1 rounded-full bg-gray-700 text-gray-300 hover:bg-gray-600 transition">
              ↻ Refresh
            </button>
          </div>
        </div>
      </div>

      {/* Two session panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">

        {/* ── Session A ── */}
        <div className="bg-gray-900 rounded-2xl border border-indigo-700 overflow-hidden">
          <div className="px-5 py-3 bg-indigo-900/30 border-b border-indigo-800 flex items-center justify-between">
            <div>
              <p className="text-indigo-300 font-bold text-sm">Session A — TA Grader 1</p>
              <p className="text-indigo-400/60 text-xs">Acquires lock · holds transaction open · COMMIT or ROLLBACK</p>
            </div>
            {aLocked && aSelected && (
              <span className="text-xs px-2 py-1 rounded-full bg-red-900/40 text-red-300 border border-red-700 animate-pulse">
                🔒 Holding #{aSelected}
              </span>
            )}
          </div>

          <div className="p-4 space-y-3">
            <div>
              <p className="text-xs text-gray-400 font-semibold uppercase tracking-wider mb-1">
                Submission Queue ({submissions.length} rows)
              </p>
              {loading
                ? <p className="text-gray-500 text-xs animate-pulse">Loading...</p>
                : <SubTable submissions={submissions} selectedId={aSelected} onSelect={setASelected} lockedIds={lockedIds} />
              }
            </div>

            <div>
              <p className="text-xs text-gray-400 font-semibold uppercase tracking-wider mb-1">
                Assign Score{aMaxScore != null ? ` (max: ${aMaxScore})` : ' (0–100)'}
              </p>
              <input
                type="number" min="0"
                max={aMaxScore != null ? aMaxScore : 100}
                placeholder={aMaxScore != null ? `0 – ${aMaxScore}` : 'e.g. 85'}
                className="w-full px-3 py-2 rounded-lg bg-gray-800 border border-gray-600 text-white text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                value={aScore}
                onChange={e => setAScore(e.target.value)}
              />
              {aMaxScore != null && (
                <p className="text-xs text-yellow-400/70 mt-1">
                  ⚠ Score outside 0–{aMaxScore} will trigger auto ROLLBACK
                </p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={handleAcquire}
                disabled={!aSelected || aBusy || aLocked}
                className="py-2 rounded-lg bg-indigo-700 hover:bg-indigo-600 text-white text-xs font-bold transition disabled:opacity-40"
              >
                🔒 Acquire Lock
              </button>
              <button
                onClick={handleCommit}
                disabled={!aLocked || !aScore || aBusy}
                className="py-2 rounded-lg bg-green-700 hover:bg-green-600 text-white text-xs font-bold transition disabled:opacity-40"
              >
                ✅ Commit & Update
              </button>
            </div>

            <div className="bg-gray-800/50 rounded-lg p-3 text-xs text-gray-400 space-y-1">
              <p>1. Select a submission row above</p>
              <p>2. Click <span className="text-indigo-300 font-semibold">Acquire Lock</span> → FOR UPDATE NOWAIT</p>
              <p>3. Enter score → <span className="text-green-300 font-semibold">Commit</span> to save</p>
              <p>4. Enter invalid score → <span className="text-red-300 font-semibold">auto ROLLBACK</span> triggered</p>
            </div>
          </div>
        </div>

        {/* ── Session B ── */}
        <div className="bg-gray-900 rounded-2xl border border-rose-700 overflow-hidden">
          <div className="px-5 py-3 bg-rose-900/20 border-b border-rose-800">
            <p className="text-rose-300 font-bold text-sm">Session B — TA Grader 2</p>
            <p className="text-rose-400/60 text-xs">Attempts to grade · conflicts if Session A holds the lock</p>
          </div>

          <div className="p-4 space-y-3">
            <div>
              <p className="text-xs text-gray-400 font-semibold uppercase tracking-wider mb-1">
                Submission Queue ({submissions.length} rows)
              </p>
              {loading
                ? <p className="text-gray-500 text-xs animate-pulse">Loading...</p>
                : <SubTable submissions={submissions} selectedId={bSelected} onSelect={setBSelected} lockedIds={lockedIds} />
              }
            </div>

            <div>
              <p className="text-xs text-gray-400 font-semibold uppercase tracking-wider mb-1">Assign Score (0–100)</p>
              <input
                type="number" min="0" max="100" placeholder="e.g. 50"
                className="w-full px-3 py-2 rounded-lg bg-gray-800 border border-gray-600 text-white text-sm focus:outline-none focus:ring-2 focus:ring-rose-500"
                value={bScore}
                onChange={e => setBScore(e.target.value)}
              />
            </div>

            <button
              onClick={handleConflict}
              disabled={!bSelected || bBusy}
              className="w-full py-2.5 rounded-lg bg-rose-700 hover:bg-rose-600 text-white text-sm font-bold transition disabled:opacity-40 flex items-center justify-center gap-2"
            >
              {bBusy ? (
                <>
                  <svg className="animate-spin w-4 h-4" fill="none" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                  </svg>
                  Attempting...
                </>
              ) : '⚡ Commit Row Lock & Update'}
            </button>

            <div className="bg-gray-800/50 rounded-lg p-3 text-xs text-gray-400 space-y-1">
              <p>• Select the <span className="text-red-300 font-semibold">same row</span> as Session A → get HTTP 409 conflict</p>
              <p>• Select a <span className="text-green-300 font-semibold">different row</span> → grades successfully (no conflict)</p>
              <p>• Uses <code className="bg-gray-700 px-1 rounded">FOR UPDATE NOWAIT</code> — fails immediately if locked</p>
            </div>
          </div>
        </div>
      </div>

      {/* Console */}
      <div className="bg-gray-950 rounded-2xl border border-gray-700 overflow-hidden">
        <div className="px-5 py-2.5 bg-gray-900 border-b border-gray-700 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-red-500" />
            <div className="w-3 h-3 rounded-full bg-yellow-500" />
            <div className="w-3 h-3 rounded-full bg-green-500" />
            <span className="text-gray-500 text-xs font-mono ml-2">
              transaction console · {lockedIds.length} active lock{lockedIds.length !== 1 ? 's' : ''}
            </span>
          </div>
          <button onClick={clear} className="text-xs text-gray-600 hover:text-gray-400 transition">Clear</button>
        </div>
        <div ref={logRef} className="p-4 h-44 overflow-y-auto space-y-0.5">
          {log.length === 0
            ? <p className="text-gray-700 text-xs font-mono italic">Waiting for activity...</p>
            : log.map(e => (
              <div key={e.id} className="font-mono text-xs leading-relaxed">
                <span className="text-gray-600 mr-2">[{e.time}]</span>
                <span style={{ color: COLORS[e.type] || COLORS.info }}>{e.msg}</span>
              </div>
            ))
          }
        </div>
      </div>

    </div>
  );
};

export default TransactionDemo;
