import React, { useState, useEffect } from 'react';
import { useToast } from '../components/Toast';
import Sidebar from '../components/Sidebar';
import ReportViewer from '../components/ReportViewer';
import SqlQueryPanel from '../components/SqlQueryPanel';
import TransactionDemo from '../components/TransactionDemo';
import axios from 'axios';
import { openReportInNewTab } from '../openReport';

const getSectionLabel = (id) => ({ 1: 'A', 2: 'B', 3: 'C', 4: 'D' }[id] || id || 'A');

const MENU = [
  { id: 'submissions',   label: 'Submissions',        icon: '📥' },
  { id: 'reports',       label: 'Similarity Reports',  icon: '🔍' },
  { id: 'courses',       label: 'My Courses',          icon: '📚' },
  { id: 'transactions',  label: 'Transactions',        icon: '⚡' },
  { id: 'queries',       label: 'SQL Queries',         icon: '🗄️' },
];

// ── Shared left panel ────────────────────────────────────────────────────────
const LeftPanel = ({ courses, activeCourse, onCourseSelect, assignments, activeAssignmentId, onAssignmentSelect, assignLoading }) => (
  <div className="w-full lg:w-64 flex-shrink-0 space-y-4">
    {/* Courses */}
    <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="px-4 py-3 bg-indigo-600 text-white font-semibold text-sm">Assigned Offerings</div>
      {courses.length === 0
        ? <p className="p-4 text-sm text-gray-500 dark:text-gray-400 italic">No offerings assigned.</p>
        : (
          <ul className="divide-y divide-gray-100 dark:divide-gray-700">
            {courses.map(c => (
              <li key={c.id} onClick={() => onCourseSelect(c)}
                className={`p-4 cursor-pointer transition ${activeCourse?.id === c.id
                  ? 'bg-indigo-50 dark:bg-indigo-900/20 border-l-4 border-indigo-600'
                  : 'hover:bg-gray-50 dark:hover:bg-gray-700/50'}`}>
                <span className="font-medium text-gray-900 dark:text-white text-sm block">
                  {c.course_code} — Sec {getSectionLabel(c.section_id)}
                </span>
                <span className="text-xs text-gray-500 dark:text-gray-400">{c.name}</span>
                <span className="mt-1 inline-block text-xs px-2 py-0.5 rounded-full bg-gray-100 dark:bg-gray-700 text-gray-600 dark:text-gray-300">
                  Group {c.group_no}
                </span>
              </li>
            ))}
          </ul>
        )
      }
    </div>

    {/* Assignments */}
    <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="px-4 py-3 bg-gray-800 dark:bg-gray-700 text-white font-semibold text-sm">Assignments</div>
      {!activeCourse
        ? <p className="p-4 text-sm text-gray-500 dark:text-gray-400 italic">Select a course first.</p>
        : assignLoading
          ? <p className="p-4 text-sm text-gray-400 animate-pulse">Loading...</p>
          : assignments.length === 0
            ? <p className="p-4 text-sm text-gray-500 dark:text-gray-400 italic">No assignments.</p>
            : (
              <ul className="divide-y divide-gray-100 dark:divide-gray-700">
                {assignments.map(a => (
                  <li key={a.id} onClick={() => onAssignmentSelect(a.id)}
                    className={`p-4 cursor-pointer transition text-sm ${activeAssignmentId === a.id
                      ? 'bg-gray-50 dark:bg-gray-700/50 border-l-4 border-gray-800 dark:border-gray-400'
                      : 'hover:bg-gray-50 dark:hover:bg-gray-700/50'}`}>
                    <span className="font-medium text-gray-900 dark:text-white block">{a.title}</span>
                    {a.due_date && (
                      <span className="text-xs text-gray-400">Due: {new Date(a.due_date).toLocaleDateString()}</span>
                    )}
                  </li>
                ))}
              </ul>
            )
      }
    </div>
  </div>
);

// ── Main ─────────────────────────────────────────────────────────────────────
const TADashboard = () => {
  const { showToast } = useToast();
  const [activeMenu, setActiveMenu] = useState('submissions');

  const [courses, setCourses]           = useState([]);
  const [assignments, setAssignments]   = useState([]);
  const [activeCourse, setActiveCourse] = useState(null);
  const [activeAssignmentId, setActiveAssignmentId] = useState(null);
  const [isLoading, setIsLoading]       = useState(true);
  const [assignLoading, setAssignLoading] = useState(false);

  // Submissions tab
  const [submissions, setSubmissions]     = useState([]);
  const [subsLoading, setSubsLoading]     = useState(false);
  const [gradingState, setGradingState]   = useState({});
  const [gradeInputs, setGradeInputs]     = useState({});

  // Reports tab
  const [reports, setReports]             = useState([]);
  const [reportsLoading, setReportsLoading] = useState(false);
  const [reportThreshold, setReportThreshold] = useState('');
  const [savingReport, setSavingReport]   = useState({});
  const [openingReport, setOpeningReport] = useState({});
  const [mlRunning, setMlRunning]         = useState(false);  // manual ML trigger status

  // Report viewer (kept for future use)
  const [reportOpen, setReportOpen]       = useState(false);
  const [reportSub, setReportSub]         = useState(null);

  // Load courses
  useEffect(() => {
    axios.get('http://localhost:8000/api/ta/courses', { params: { user_id: localStorage.getItem('user_id') } })
      .then(res => {
        const c = res.data.courses || [];
        setCourses(c);
        if (c.length > 0) setActiveCourse(c[0]);
      })
      .catch(() => showToast('Failed to load courses.', 'error'))
      .finally(() => setIsLoading(false));
  }, []);

  // Load assignments when course changes
  useEffect(() => {
    if (!activeCourse) return;
    setAssignments([]);
    setActiveAssignmentId(null);
    setSubmissions([]);
    setReports([]);
    setAssignLoading(true);
    axios.get(`http://localhost:8000/api/ta/assignments/${activeCourse.id}`)
      .then(res => {
        const a = res.data.assignments || [];
        setAssignments(a);
        if (a.length > 0) setActiveAssignmentId(a[0].id);
      })
      .catch(err => showToast(`Failed to load assignments: ${err.response?.data?.detail || err.message}`, 'error'))
      .finally(() => setAssignLoading(false));
  }, [activeCourse]);

  // Load submissions when assignment changes (for submissions tab)
  useEffect(() => {
    if (!activeAssignmentId) return;
    setSubsLoading(true);
    axios.get(`http://localhost:8000/api/ta/submissions/${activeAssignmentId}`)
      .then(res => {
        const subs = res.data.submissions || [];
        setSubmissions(subs);
        // Pre-fill grade inputs with existing scores
        const inputs = {};
        subs.forEach(s => { if (s.score !== null) inputs[s.submission_id] = s.score.toString(); });
        setGradeInputs(inputs);
      })
      .catch(() => showToast('Failed to load submissions.', 'error'))
      .finally(() => setSubsLoading(false));
  }, [activeAssignmentId]);

  // Load reports when assignment changes (for reports tab)
  useEffect(() => {
    if (!activeAssignmentId) return;
    setReportsLoading(true);
    const params = reportThreshold !== '' ? { threshold: parseFloat(reportThreshold) } : {};
    axios.get(`http://localhost:8000/api/ta/similarity-reports/${activeAssignmentId}`, { params })
      .then(res => setReports(res.data.reports || []))
      .catch(() => setReports([]))
      .finally(() => setReportsLoading(false));
  }, [activeAssignmentId]);

  const applyThreshold = () => {
    if (!activeAssignmentId) return;
    setReportsLoading(true);
    const params = reportThreshold !== '' ? { threshold: parseFloat(reportThreshold) } : {};
    axios.get(`http://localhost:8000/api/ta/similarity-reports/${activeAssignmentId}`, { params })
      .then(res => setReports(res.data.reports || []))
      .catch(() => showToast('Failed to apply threshold.', 'error'))
      .finally(() => setReportsLoading(false));
  };

  const openReport = (r) => {
    setOpeningReport(p => ({ ...p, [r.report_id]: true }));
    openReportInNewTab(r.new_submission_id, r.old_submission_id)
      .then(res => showToast(res || 'Report opened in a new tab.', 'success'))
      .catch(err => showToast(err.response?.data?.detail || 'Failed to open report.', 'error'))
      .finally(() => setOpeningReport(p => ({ ...p, [r.report_id]: false })));
  };

  const saveReport = (r) => {
    const threshold = reportThreshold !== '' ? parseFloat(reportThreshold) : r.threshold_used;
    const isFlagged = threshold != null
      ? (parseFloat(r.similarity_percentage) >= threshold ? 1 : 0)
      : r.is_flagged;
    setSavingReport(p => ({ ...p, [r.report_id]: true }));
    axios.put(`http://localhost:8000/api/ta/save-report`, null, {
      params: { report_id: r.report_id, threshold, is_flagged: isFlagged }
    })
      .then(() => {
        showToast('Report saved to database.', 'success');
        setReports(prev => prev.map(rep => rep.report_id === r.report_id
          ? { ...rep, threshold_used: threshold, is_flagged: isFlagged }
          : rep
        ));
      })
      .catch(err => showToast(err.response?.data?.detail || 'Failed to save.', 'error'))
      .finally(() => setSavingReport(p => ({ ...p, [r.report_id]: false })));
  };

  // Manual ML trigger — runs synchronously so errors are visible
  const triggerML = (submissionId) => {
    setMlRunning(true);
    showToast(`Running ML check for submission #${submissionId}...`, 'success');
    axios.post(`http://localhost:8000/api/ta/debug/run-ml/${submissionId}`)
      .then(res => {
        const data = res.data;
        console.log('[ML Debug]', data);
        data.steps?.forEach(s => console.log(' ', s));

        const hasSaved = data.steps?.some(s => s.includes('✓ Saved to similarityreport'));
        const hasRealError = data.error && !data.error.includes('Duplicate') && !data.error.includes('1062');

        if (hasRealError) {
          showToast(`ML Error: ${data.error}`, 'error');
        } else if (hasSaved) {
          showToast('✓ ML complete — similarity report saved!', 'success');
          if (activeAssignmentId) {
            const params = reportThreshold !== '' ? { threshold: parseFloat(reportThreshold) } : {};
            axios.get(`http://localhost:8000/api/ta/similarity-reports/${activeAssignmentId}`, { params })
              .then(r => setReports(r.data.reports || []));
          }
        } else {
          const lastStep = data.steps?.[data.steps.length - 1] || 'Done';
          showToast(`ML: ${lastStep}`, 'success');
          // Still refresh reports in case something was saved
          if (activeAssignmentId) {
            axios.get(`http://localhost:8000/api/ta/similarity-reports/${activeAssignmentId}`)
              .then(r => setReports(r.data.reports || []));
          }
        }
      })
      .catch(err => showToast(err.response?.data?.detail || 'ML trigger failed.', 'error'))
      .finally(() => setMlRunning(false));
  };

  const submitGrade = async (submissionId) => {
    const score = gradeInputs[submissionId];
    if (score === undefined || score === '') { showToast('Enter a score first.', 'error'); return; }
    setGradingState(p => ({ ...p, [submissionId]: true }));
    try {
      await axios.post('http://localhost:8000/api/ta/grade-submission', {
        submission_id: submissionId,
        score: parseFloat(score),
        ta_user_id: parseInt(localStorage.getItem('user_id')),
      });
      showToast('Grade saved!', 'success');
      setSubmissions(p => p.map(s => s.submission_id === submissionId
        ? { ...s, score: parseFloat(score), graded_by: localStorage.getItem('username') }
        : s
      ));
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to save grade.', 'error');
    } finally {
      setGradingState(p => ({ ...p, [submissionId]: false }));
    }
  };

  // Debug output is protected by the JWT, so fetch it with axios and show it in a new tab.
  const openDebug = async (assignmentId) => {
    try {
      const res = await axios.get(`http://localhost:8000/api/ta/debug/submissions/${assignmentId}`);
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' });
      window.open(URL.createObjectURL(blob), '_blank');
    } catch (err) {
      showToast(err.response?.data?.detail || 'Could not load debug info.', 'error');
    }
  };

  const openFile = (filePath) => {
    if (!filePath) { showToast('No file path stored.', 'error'); return; }
    axios.get(`http://localhost:8000/api/ta/open-file?path=${encodeURIComponent(filePath)}`)
      .then(res => showToast(res.data.message || 'File opened.', 'success'))
      .catch(err => showToast(err.response?.data?.detail || 'Could not open file.', 'error'));
  };

  if (isLoading) return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 flex items-center justify-center">
      <div className="text-gray-500 dark:text-gray-400 animate-pulse text-lg">Loading dashboard...</div>
    </div>
  );

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 transition-colors duration-200">
      <Sidebar title="TA Grading Portal" menuItems={MENU} activeItem={activeMenu} onSelect={setActiveMenu} role="TA" />

      <main className="pt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">

          {/* ══ TAB: SUBMISSIONS ══════════════════════════════════════════════ */}
          {activeMenu === 'submissions' && (
            <div className="flex flex-col lg:flex-row gap-6">
              <LeftPanel
                courses={courses} activeCourse={activeCourse} onCourseSelect={setActiveCourse}
                assignments={assignments} activeAssignmentId={activeAssignmentId}
                onAssignmentSelect={setActiveAssignmentId} assignLoading={assignLoading}
              />

              <div className="flex-1">
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">
                  <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/50">
                    <h2 className="font-bold text-gray-900 dark:text-white">
                      {activeCourse ? `${activeCourse.course_code} (Sec ${getSectionLabel(activeCourse.section_id)}) — Submissions` : 'Submissions'}
                    </h2>
                    <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                      All student submissions · Click a row to open the file · Enter score and save to grade
                    </p>
                  </div>

                  {subsLoading ? (
                    <div className="p-12 text-center text-gray-500 dark:text-gray-400 animate-pulse">Loading submissions...</div>
                  ) : !activeAssignmentId ? (
                    <div className="p-12 text-center text-gray-500 dark:text-gray-400 italic">Select a course and assignment.</div>
                  ) : submissions.length === 0 ? (
                    <div className="p-12 text-center">
                      <div className="text-4xl mb-3">📭</div>
                      <p className="text-gray-500 dark:text-gray-400">No submissions yet for this assignment.</p>
                    </div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="min-w-full text-sm">
                        <thead>
                          <tr className="border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/30">
                            {['#', 'Student', 'Roll No.', 'Submitted At', 'Late?', 'Score', 'Graded By', 'Action'].map(h => (
                              <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{h}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                          {submissions.map(sub => (
                            <tr key={sub.submission_id} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition">
                              <td className="px-4 py-3 text-gray-400 text-xs">#{sub.submission_id}</td>
                              <td className="px-4 py-3 font-medium text-gray-900 dark:text-white">{sub.student_name}</td>
                              <td className="px-4 py-3 text-gray-500 dark:text-gray-400">{sub.roll_number}</td>
                              <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs">
                                {sub.submitted_at ? new Date(sub.submitted_at).toLocaleString() : '—'}
                              </td>
                              <td className="px-4 py-3">
                                {sub.is_late
                                  ? <span className="px-2 py-0.5 rounded-full bg-orange-100 dark:bg-orange-900/40 text-orange-700 dark:text-orange-300 text-xs font-semibold">Late</span>
                                  : <span className="px-2 py-0.5 rounded-full bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300 text-xs">On time</span>
                                }
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex items-center gap-2">
                                  <input
                                    type="number" min="0" max="100" placeholder="0–100"
                                    className="w-20 px-2 py-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                                    value={gradeInputs[sub.submission_id] ?? (sub.score !== null ? sub.score : '')}
                                    onChange={e => setGradeInputs(p => ({ ...p, [sub.submission_id]: e.target.value }))}
                                  />
                                  {sub.score !== null && (
                                    <span className="text-xs text-green-600 dark:text-green-400 font-semibold">✓ {sub.score}</span>
                                  )}
                                </div>
                              </td>
                              <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs">
                                {sub.graded_by || <span className="italic text-gray-400">Not graded</span>}
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex items-center gap-3">
                                  <button
                                    onClick={() => openFile(sub.file_path)}
                                    className="text-xs text-blue-600 dark:text-blue-400 hover:text-blue-800 font-semibold transition"
                                    title={sub.file_path}
                                  >
                                    Open File
                                  </button>
                                  <button
                                    onClick={() => submitGrade(sub.submission_id)}
                                    disabled={gradingState[sub.submission_id]}
                                    className="text-xs text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 font-semibold transition disabled:opacity-50"
                                  >
                                    {gradingState[sub.submission_id] ? '...' : 'Save Grade'}
                                  </button>
                                  <button
                                    onClick={() => triggerML(sub.submission_id)}
                                    disabled={mlRunning}
                                    className="text-xs text-orange-600 dark:text-orange-400 hover:text-orange-800 font-semibold transition disabled:opacity-50"
                                    title="Manually run ML plagiarism check for this submission"
                                  >
                                    {mlRunning ? '⏳ Running...' : '🔬 Run ML'}
                                  </button>
                                  <button
                                    onClick={() => openDebug(sub.assignment_id)}
                                    className="text-xs text-gray-400 hover:text-gray-600 transition"
                                    title="Open debug info in browser"
                                  >
                                    🔎
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* ══ TAB: SIMILARITY REPORTS ═══════════════════════════════════════ */}
          {activeMenu === 'reports' && (
            <div className="flex flex-col lg:flex-row gap-6">
              <LeftPanel
                courses={courses} activeCourse={activeCourse} onCourseSelect={setActiveCourse}
                assignments={assignments} activeAssignmentId={activeAssignmentId}
                onAssignmentSelect={setActiveAssignmentId} assignLoading={assignLoading}
              />

              <div className="flex-1">
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">

                  {/* Header with threshold control */}
                  <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/50">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <h2 className="font-bold text-gray-900 dark:text-white">Similarity Reports</h2>
                        <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                          Set a threshold → rows above it are flagged 🚩 · Click "View Report" to open highlighted diff · "Save" to store verdict in DB
                        </p>
                      </div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <label className="text-xs font-semibold text-gray-600 dark:text-gray-400 whitespace-nowrap">Threshold:</label>
                        <input
                          type="number" min="0" max="100" placeholder="e.g. 75"
                          className="w-20 px-2 py-1.5 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                          value={reportThreshold}
                          onChange={e => setReportThreshold(e.target.value)}
                          onKeyDown={e => e.key === 'Enter' && applyThreshold()}
                        />
                        <span className="text-xs text-gray-400">%</span>
                        <button onClick={applyThreshold}
                          className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold transition">
                          Apply
                        </button>
                        <button onClick={applyThreshold}
                          className="px-3 py-1.5 rounded-lg bg-gray-200 dark:bg-gray-700 hover:bg-gray-300 dark:hover:bg-gray-600 text-gray-700 dark:text-gray-300 text-xs font-semibold transition"
                          title="Refresh reports from database">
                          ↻ Refresh
                        </button>
                        {reportThreshold !== '' && (
                          <button onClick={() => { setReportThreshold(''); applyThreshold(); }}
                            className="text-xs text-gray-400 hover:text-red-500 transition">✕ clear</button>
                        )}
                        {reports.length > 0 && (
                          <div className="flex gap-2">
                            <span className="px-2 py-1 rounded-full bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-xs font-semibold">
                              🚩 {reports.filter(r => r.is_flagged).length} Flagged
                            </span>
                            <span className="px-2 py-1 rounded-full bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 text-xs font-semibold">
                              ✓ {reports.filter(r => !r.is_flagged).length} Clear
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {mlRunning && (
                    <div className="px-6 py-3 bg-orange-50 dark:bg-orange-900/20 border-b border-orange-200 dark:border-orange-800 flex items-center gap-2">
                      <svg className="animate-spin w-4 h-4 text-orange-500" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                      </svg>
                      <span className="text-xs font-semibold text-orange-700 dark:text-orange-300">
                        ML plagiarism check is running... this may take a few seconds.
                      </span>
                    </div>
                  )}

                  {reportsLoading ? (
                    <div className="p-12 text-center text-gray-500 dark:text-gray-400 animate-pulse">Loading reports...</div>
                  ) : !activeAssignmentId ? (
                    <div className="p-12 text-center text-gray-500 dark:text-gray-400 italic">Select a course and assignment.</div>
                  ) : reports.length === 0 ? (
                    <div className="p-12 text-center">
                      <div className="text-4xl mb-3">🔍</div>
                      <p className="text-gray-500 dark:text-gray-400 font-medium">No similarity reports yet.</p>
                      <p className="text-xs text-gray-400 mt-2 max-w-sm mx-auto">
                        Reports are generated when a student submits and there is at least one other submission for the same assignment to compare against.
                      </p>
                      <button
                        onClick={() => openDebug(activeAssignmentId)}
                        className="mt-4 px-3 py-1.5 rounded-lg bg-gray-200 dark:bg-gray-700 text-gray-700 dark:text-gray-300 text-xs font-semibold hover:bg-gray-300 transition"
                      >
                        🔎 Debug: Check DB state
                      </button>
                    </div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="min-w-full text-sm">
                        <thead>
                          <tr className="border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/30">
                            {['Report #', 'Submission A', 'Submission B', 'Similarity %', 'Threshold', 'Status', 'Compared At', 'Actions'].map(h => (
                              <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{h}</th>
                            ))}
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                          {reports.map(r => (
                            <tr key={r.report_id} className={`transition ${r.is_flagged
                              ? 'bg-red-50 dark:bg-red-900/10 hover:bg-red-100 dark:hover:bg-red-900/20'
                              : 'hover:bg-gray-50 dark:hover:bg-gray-700/50'}`}>
                              <td className="px-4 py-3 text-gray-400 text-xs">#{r.report_id}</td>
                              <td className="px-4 py-3">
                                <p className="font-medium text-gray-900 dark:text-white">#{r.new_submission_id}</p>
                                <p className="text-xs text-gray-400">{r.new_student_name}</p>
                              </td>
                              <td className="px-4 py-3">
                                <p className="font-medium text-gray-900 dark:text-white">#{r.old_submission_id}</p>
                                <p className="text-xs text-gray-400">{r.old_student_name}</p>
                              </td>
                              <td className="px-4 py-3">
                                <span className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-bold ${r.is_flagged
                                  ? 'bg-red-600 text-white' : 'bg-green-100 dark:bg-green-900/40 text-green-800 dark:text-green-200'}`}>
                                  {r.is_flagged ? '🚩' : '✓'} {parseFloat(r.similarity_percentage).toFixed(1)}%
                                </span>
                              </td>
                              <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-sm">
                                {r.threshold_used != null ? `${r.threshold_used}%` : '—'}
                              </td>
                              <td className="px-4 py-3">
                                {r.is_flagged
                                  ? <span className="px-2 py-0.5 rounded-full bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 text-xs font-semibold">Flagged</span>
                                  : <span className="px-2 py-0.5 rounded-full bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300 text-xs">Clear</span>
                                }
                              </td>
                              <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs">
                                {r.compared_at ? new Date(r.compared_at).toLocaleString() : '—'}
                              </td>
                              <td className="px-4 py-3">
                                <div className="flex items-center gap-3">
                                  <button
                                    onClick={() => openReport(r)}
                                    disabled={openingReport[r.report_id]}
                                    className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 transition disabled:opacity-50"
                                  >
                                    {openingReport[r.report_id] ? 'Opening...' : 'View Report'}
                                  </button>
                                  <button
                                    onClick={() => saveReport(r)}
                                    disabled={savingReport[r.report_id]}
                                    className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 hover:text-emerald-800 transition disabled:opacity-50"
                                  >
                                    {savingReport[r.report_id] ? '...' : 'Save'}
                                  </button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {/* ══ TAB: MY COURSES ═══════════════════════════════════════════════ */}
          {activeMenu === 'courses' && (
            <div>
              <div className="mb-6">
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">📚 My Courses</h1>
              </div>
              {courses.length === 0 ? (
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-12 text-center">
                  <p className="text-gray-500 dark:text-gray-400">No courses assigned yet.</p>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {courses.map(c => (
                    <div key={c.id} className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-5 shadow-sm">
                      <div className="flex items-start justify-between">
                        <div>
                          <span className="text-xs font-bold text-indigo-600 dark:text-indigo-400 uppercase">{c.course_code}</span>
                          <h3 className="font-bold text-gray-900 dark:text-white mt-1">{c.name}</h3>
                        </div>
                        <span className="text-xs px-2 py-1 rounded-full bg-indigo-100 dark:bg-indigo-900/40 text-indigo-800 dark:text-indigo-200 font-semibold">
                          Sec {getSectionLabel(c.section_id)}
                        </span>
                      </div>
                      <div className="mt-3">
                        <span className="text-xs px-2 py-1 rounded-full bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300">
                          Group {c.group_no}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ══ TAB: SQL QUERIES ══════════════════════════════════════════════ */}
          {activeMenu === 'queries' && (
            <div className="max-w-7xl mx-auto">
              <SqlQueryPanel role="ta" />
            </div>
          )}

          {/* ══ TAB: TRANSACTIONS ═════════════════════════════════════════════ */}
          {activeMenu === 'transactions' && (
            <div className="max-w-7xl mx-auto space-y-4">
              <div>
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">⚡ Transactions</h1>
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                  Task 6 — Demonstrate conflicting DB transactions with FOR UPDATE NOWAIT row locking
                </p>
              </div>

              {/* Assignment picker */}
              <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-4">
                <p className="text-sm font-semibold text-gray-700 dark:text-gray-300 mb-2">Select Assignment</p>
                {assignments.length === 0 ? (
                  <p className="text-sm text-gray-500 dark:text-gray-400 italic">
                    Go to Submissions tab first and select a course to load assignments.
                  </p>
                ) : (
                  <div className="flex gap-2 flex-wrap">
                    {assignments.map(a => (
                      <button
                        key={a.id}
                        onClick={() => setActiveAssignmentId(a.id)}
                        className={`px-4 py-2 rounded-xl text-sm font-medium transition ${
                          activeAssignmentId === a.id
                            ? 'bg-indigo-600 text-white shadow-md'
                            : 'bg-gray-100 dark:bg-gray-700 text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-600'
                        }`}
                      >
                        {a.title}
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <TransactionDemo assignmentId={activeAssignmentId} />
            </div>
          )}

        </div>
      </main>

      {reportOpen && reportSub && (
        <ReportViewer isOpen={reportOpen} submission={reportSub} role="ta" onClose={() => setReportOpen(false)} />
      )}
    </div>
  );
};

export default TADashboard;
