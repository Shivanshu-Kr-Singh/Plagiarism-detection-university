import React, { useState, useEffect } from 'react';
import { useToast } from '../components/Toast';
import Sidebar from '../components/Sidebar';
import ReportViewer from '../components/ReportViewer';
import CollusionGraph from '../components/CollusionGraph';
import SqlQueryPanel from '../components/SqlQueryPanel';
import axios from 'axios';
import { openReportInNewTab } from '../openReport';

const getSectionLabel = (id) => ({ 1: 'A', 2: 'B', 3: 'C', 4: 'D' }[id] || id || 'A');

// Safely extract error message from FastAPI responses (detail can be string or array)
const getErrMsg = (err, fallback = 'An error occurred.') => {
  const detail = err?.response?.data?.detail;
  if (!detail) return fallback;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map(d => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join(', ');
  return fallback;
};

const MENU = [
  { id: 'assignments', label: 'Create Assignment',  icon: '📝' },
  { id: 'view',        label: 'Submissions',         icon: '📥' },
  { id: 'reports',     label: 'Similarity Reports',  icon: '🔍' },
  { id: 'graph',       label: 'Collusion Graph',     icon: '🕸' },
  { id: 'ta',          label: 'Assign TA',           icon: '🎓' },
  { id: 'students',    label: 'Student Groups',      icon: '👥' },
  { id: 'tagroups',    label: 'TA Groups',           icon: '🏷️' },
  { id: 'queries',     label: 'SQL Queries',         icon: '🗄️' },
];

const Card = ({ children, className = '' }) => (
  <div className={`bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 shadow-sm ${className}`}>
    {children}
  </div>
);

const CardHeader = ({ children, accent = 'blue' }) => {
  const colors = {
    blue:   'bg-blue-50 dark:bg-blue-900/20 border-b border-blue-200 dark:border-blue-800 text-blue-900 dark:text-blue-100',
    indigo: 'bg-indigo-50 dark:bg-indigo-900/20 border-b border-indigo-200 dark:border-indigo-800 text-indigo-900 dark:text-indigo-100',
    green:  'bg-green-50 dark:bg-green-900/20 border-b border-green-200 dark:border-green-800 text-green-900 dark:text-green-100',
    violet: 'bg-violet-50 dark:bg-violet-900/20 border-b border-violet-200 dark:border-violet-800 text-violet-900 dark:text-violet-100',
  };
  return (
    <div className={`px-6 py-4 font-semibold text-base flex items-center justify-between rounded-t-2xl ${colors[accent]}`}>
      {children}
    </div>
  );
};

const Label = ({ children }) => (
  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">{children}</label>
);

const Input = (props) => (
  <input {...props} className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 transition placeholder-gray-400 dark:placeholder-gray-500" />
);

const Select = ({ children, ...props }) => (
  <select {...props} className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 transition">
    {children}
  </select>
);

// Shared left panel for Submissions and Reports tabs
const InstrLeftPanel = ({ courses, viewCourse, onCourseSelect, viewAssignments, viewAssignmentId, onAssignmentSelect, isLoadingAssignments }) => (
  <div className="w-full lg:w-64 flex-shrink-0 space-y-4">
    <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="px-4 py-3 bg-blue-600 text-white font-semibold text-sm">My Courses</div>
      {courses.length === 0
        ? <p className="p-4 text-sm text-gray-500 dark:text-gray-400 italic">No courses assigned.</p>
        : (
          <ul className="divide-y divide-gray-100 dark:divide-gray-700">
            {courses.map(c => (
              <li key={c.id} onClick={() => onCourseSelect(c)}
                className={`p-4 cursor-pointer transition ${viewCourse?.id === c.id
                  ? 'bg-blue-50 dark:bg-blue-900/20 border-l-4 border-blue-600'
                  : 'hover:bg-gray-50 dark:hover:bg-gray-700/50'}`}>
                <span className="font-medium text-gray-900 dark:text-white text-sm block">
                  {c.course_code} � Sec {getSectionLabel(c.section_id)}
                </span>
                <span className="text-xs text-gray-500 dark:text-gray-400">{c.name}</span>
              </li>
            ))}
          </ul>
        )
      }
    </div>

    <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden">
      <div className="px-4 py-3 bg-gray-800 dark:bg-gray-700 text-white font-semibold text-sm">Assignments</div>
      {viewCourse === null
        ? <p className="p-4 text-sm text-gray-500 dark:text-gray-400 italic">Select a course first.</p>
        : isLoadingAssignments
          ? <p className="p-4 text-sm text-gray-400 animate-pulse">Loading...</p>
          : viewAssignments.length === 0
            ? <p className="p-4 text-sm text-gray-500 dark:text-gray-400 italic">No assignments.</p>
            : (
              <ul className="divide-y divide-gray-100 dark:divide-gray-700">
                {viewAssignments.map(a => (
                  <li key={a.id} onClick={() => onAssignmentSelect(a.id)}
                    className={`p-4 cursor-pointer transition text-sm ${viewAssignmentId === a.id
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

const InstructorDashboard = () => {
  const { showToast } = useToast();
  const [activeMenu, setActiveMenu] = useState('assignments');
  const [isLoading, setIsLoading]   = useState(true);
  const [isSubmitting, setIsSubmitting]   = useState(false);
  const [isSubmittingTA, setIsSubmittingTA] = useState(false);

  const [courses, setCourses]               = useState([]);
  const [tas, setTas]                       = useState([]);
  const [enrolledStudents, setEnrolledStudents] = useState([]);
  const [taAssignments, setTaAssignments]   = useState([]);
  const [groupForm, setGroupForm]           = useState({});
  const [taGroupForm, setTaGroupForm]       = useState({});
  const [assigningGroupFor, setAssigningGroupFor]     = useState(null);
  const [assigningTAGroupFor, setAssigningTAGroupFor] = useState(null);

  const [assignmentForm, setAssignmentForm] = useState({
    courseId: '', title: '', dueDate: '', maxScore: '', plagiarismThreshold: 30
  });
  const [taForm, setTaForm] = useState({ offering_id: '', ta_id: '', group_no: '1' });

  // Submissions + Reports shared state
  const [viewCourse, setViewCourse]             = useState(null);
  const [viewAssignments, setViewAssignments]   = useState([]);
  const [viewAssignmentId, setViewAssignmentId] = useState(null);
  const [isLoadingAssignments, setIsLoadingAssignments] = useState(false);

  // Submissions tab
  const [viewSubmissions, setViewSubmissions]   = useState([]);
  const [isLoadingSubmissions, setIsLoadingSubmissions] = useState(false);

  // Reports tab
  const [instrReports, setInstrReports]         = useState([]);
  const [isInstrReportsLoading, setIsInstrReportsLoading] = useState(false);
  const [reportThreshold, setReportThreshold]   = useState('');
  const [savingReport, setSavingReport]         = useState({});
  const [openingReport, setOpeningReport]       = useState({});

  // Report viewer
  const [reportOpen, setReportOpen] = useState(false);
  const [reportSub, setReportSub]   = useState(null);

  // Load all data on mount
  useEffect(() => {
    const uid = localStorage.getItem('user_id');
    Promise.all([
      axios.get('http://localhost:8000/api/instructor/courses', { params: { user_id: uid } }),
      axios.get('http://localhost:8000/api/instructor/tas'),
      axios.get('http://localhost:8000/api/instructor/enrolled-students', { params: { user_id: uid } }),
      axios.get('http://localhost:8000/api/instructor/ta-assignments', { params: { user_id: uid } }),
    ])
      .then(([cRes, tRes, eRes, taRes]) => {
        const c = cRes.data.courses || [];
        setCourses(c);
        setTas(tRes.data.tas || []);
        setEnrolledStudents(eRes.data.students || []);
        setTaAssignments(taRes.data.tas || []);
        if (c.length > 0) {
          setAssignmentForm(f => ({ ...f, courseId: c[0].id }));
          setTaForm(f => ({ ...f, offering_id: c[0].id }));
        }
        if (tRes.data.tas?.length > 0)
          setTaForm(f => ({ ...f, ta_id: tRes.data.tas[0].ta_id }));
      })
      .catch(() => showToast('Failed to load dashboard data.', 'error'))
      .finally(() => setIsLoading(false));
  }, []);

  // Load assignments when viewCourse changes
  useEffect(() => {
    if (!viewCourse) return;
    setViewAssignments([]);
    setViewAssignmentId(null);
    setViewSubmissions([]);
    setInstrReports([]);
    setIsLoadingAssignments(true);
    axios.get(`http://localhost:8000/api/instructor/assignments/${viewCourse.id}`)
      .then(res => {
        const a = res.data.assignments || [];
        setViewAssignments(a);
        if (a.length > 0) setViewAssignmentId(a[0].id);
      })
      .catch(() => showToast('Failed to load assignments.', 'error'))
      .finally(() => setIsLoadingAssignments(false));
  }, [viewCourse]);

  // Load submissions when assignment changes
  useEffect(() => {
    if (!viewAssignmentId) return;
    setIsLoadingSubmissions(true);
    axios.get(`http://localhost:8000/api/instructor/submissions/${viewAssignmentId}`)
      .then(res => setViewSubmissions(res.data.submissions || []))
      .catch(() => showToast('Failed to load submissions.', 'error'))
      .finally(() => setIsLoadingSubmissions(false));
  }, [viewAssignmentId]);

  // Load reports when assignment changes
  useEffect(() => {
    if (!viewAssignmentId) return;
    setIsInstrReportsLoading(true);
    axios.get(`http://localhost:8000/api/instructor/similarity-reports/${viewAssignmentId}`)
      .then(res => setInstrReports(res.data.reports || []))
      .catch(() => setInstrReports([]))
      .finally(() => setIsInstrReportsLoading(false));
  }, [viewAssignmentId]);

  const applyReportThreshold = () => {
    if (!viewAssignmentId) return;
    setIsInstrReportsLoading(true);
    const params = reportThreshold !== '' ? { threshold: parseFloat(reportThreshold) } : {};
    axios.get(`http://localhost:8000/api/instructor/similarity-reports/${viewAssignmentId}`, { params })
      .then(res => setInstrReports(res.data.reports || []))
      .catch(() => showToast('Failed to apply threshold.', 'error'))
      .finally(() => setIsInstrReportsLoading(false));
  };

  const openInstrReport = (r) => {
    setOpeningReport(p => ({ ...p, [r.report_id]: true }));
    openReportInNewTab(r.new_submission_id, r.old_submission_id)
      .then(res => showToast(res || 'Report opened.', 'success'))
      .catch(err => showToast(getErrMsg(err, 'Failed to open report.'), 'error'))
      .finally(() => setOpeningReport(p => ({ ...p, [r.report_id]: false })));
  };

  const saveInstrReport = (r) => {
    const threshold = reportThreshold !== '' ? parseFloat(reportThreshold) : r.threshold_used;
    const isFlagged = threshold != null
      ? (parseFloat(r.similarity_percentage) >= threshold ? 1 : 0)
      : r.is_flagged;
    setSavingReport(p => ({ ...p, [r.report_id]: true }));
    axios.put(`http://localhost:8000/api/ta/save-report`, null, {
      params: { report_id: r.report_id, threshold, is_flagged: isFlagged }
    })
      .then(() => {
        showToast('Report saved.', 'success');
        setInstrReports(prev => prev.map(rep => rep.report_id === r.report_id
          ? { ...rep, threshold_used: threshold, is_flagged: isFlagged }
          : rep
        ));
      })
      .catch(err => showToast(getErrMsg(err, 'Failed to save.'), 'error'))
      .finally(() => setSavingReport(p => ({ ...p, [r.report_id]: false })));
  };

  const handleAssignmentSubmit = async (e) => {
    e.preventDefault(); setIsSubmitting(true);
    try {
      await axios.post('http://localhost:8000/api/instructor/create-assignment', {
        offering_id: parseInt(assignmentForm.courseId),
        title: assignmentForm.title,
        deadline: assignmentForm.dueDate,
        max_score: assignmentForm.maxScore ? parseFloat(assignmentForm.maxScore) : null,
      });
      showToast('Assignment created!', 'success');
      setAssignmentForm(f => ({ ...f, title: '', dueDate: '', maxScore: '', plagiarismThreshold: 30 }));
    } catch (err) {
      const detail = err.response?.data?.detail;
      // FastAPI validation errors return an array � extract the first message
      const msg = Array.isArray(detail)
        ? detail.map(d => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join(', ')
        : (typeof detail === 'string' ? detail : 'Failed to create assignment.');
      showToast(msg, 'error');
    } finally { setIsSubmitting(false); }
  };

  const handleTASubmit = async (e) => {
    e.preventDefault(); setIsSubmittingTA(true);
    try {
      await axios.post('http://localhost:8000/api/instructor/assign-ta', taForm);
      showToast('TA assigned!', 'success');
    } catch (err) {
      showToast(getErrMsg(err, 'Failed to assign TA.'), 'error');
    } finally { setIsSubmittingTA(false); }
  };

  const handleAssignStudentGroup = async (enrollmentId) => {
    const g = groupForm[enrollmentId];
    if (!g) { showToast('Enter a group number.', 'error'); return; }
    setAssigningGroupFor(enrollmentId);
    try {
      await axios.put('http://localhost:8000/api/instructor/assign-student-group', { enrollment_id: enrollmentId, group_no: parseInt(g) });
      showToast(`Group ${g} assigned!`, 'success');
      setEnrolledStudents(p => p.map(s => s.enrollment_id === enrollmentId ? { ...s, group_no: parseInt(g) } : s));
    } catch (err) {
      showToast(getErrMsg(err, 'Failed.'), 'error');
    } finally { setAssigningGroupFor(null); }
  };

  const handleAssignTAGroup = async (taAssignmentId) => {
    const g = taGroupForm[taAssignmentId];
    if (!g) { showToast('Enter a group number.', 'error'); return; }
    setAssigningTAGroupFor(taAssignmentId);
    try {
      await axios.put('http://localhost:8000/api/instructor/assign-ta-group', { ta_assignment_id: taAssignmentId, group_no: parseInt(g) });
      showToast(`Group ${g} assigned to TA!`, 'success');
      setTaAssignments(p => p.map(t => t.ta_assignment_id === taAssignmentId ? { ...t, group_no: parseInt(g) } : t));
    } catch (err) {
      showToast(getErrMsg(err, 'Failed.'), 'error');
    } finally { setAssigningTAGroupFor(null); }
  };

  if (isLoading) return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 flex items-center justify-center">
      <div className="text-gray-500 dark:text-gray-400 animate-pulse text-lg">Loading workload...</div>
    </div>
  );

  const isWide = activeMenu === 'view' || activeMenu === 'reports' || activeMenu === 'graph';

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 transition-colors duration-200">
      <Sidebar title="Instructor Portal" menuItems={MENU} activeItem={activeMenu} onSelect={setActiveMenu} role="Instructor" />
      <main className="pt-16">
        <div className={`${isWide ? 'max-w-7xl' : 'max-w-5xl'} mx-auto px-4 sm:px-6 lg:px-8 py-8`}>

          {/* -- CREATE ASSIGNMENT ------------------------------------------ */}
          {activeMenu === 'assignments' && (
            <Card>
              <CardHeader accent="blue">
                New Assignment
                <span className="text-xs px-2 py-1 rounded-full bg-blue-200 dark:bg-blue-800 text-blue-800 dark:text-blue-200">ML Threshold Config</span>
              </CardHeader>
              <form onSubmit={handleAssignmentSubmit} className="p-6 space-y-5">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div><Label>Course</Label>
                    <Select required value={assignmentForm.courseId} onChange={e => setAssignmentForm({ ...assignmentForm, courseId: e.target.value })}>
                      {courses.map(c => <option key={c.id} value={c.id}>{c.course_code} - Sec {getSectionLabel(c.section_id)}</option>)}
                    </Select>
                  </div>
                  <div><Label>Assignment Title</Label>
                    <Input required placeholder="e.g. Lab 1: Database Normalization" value={assignmentForm.title} onChange={e => setAssignmentForm({ ...assignmentForm, title: e.target.value })} />
                  </div>
                  <div><Label>Deadline</Label>
                    <Input type="datetime-local" required value={assignmentForm.dueDate} onChange={e => setAssignmentForm({ ...assignmentForm, dueDate: e.target.value })} />
                  </div>
                  <div><Label>Max Score</Label>
                    <Input type="number" placeholder="100" value={assignmentForm.maxScore} onChange={e => setAssignmentForm({ ...assignmentForm, maxScore: e.target.value })} />
                  </div>
                </div>
                <button type="submit" disabled={isSubmitting || courses.length === 0}
                  className="w-full py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm transition disabled:opacity-50">
                  {isSubmitting ? 'Creating...' : 'Create Assignment'}
                </button>
              </form>
            </Card>
          )}

          {/* -- SUBMISSIONS ------------------------------------------------ */}
          {activeMenu === 'view' && (
            <div className="flex flex-col lg:flex-row gap-6">
              <InstrLeftPanel courses={courses} viewCourse={viewCourse} onCourseSelect={setViewCourse}
                viewAssignments={viewAssignments} viewAssignmentId={viewAssignmentId}
                onAssignmentSelect={setViewAssignmentId} isLoadingAssignments={isLoadingAssignments} />
              <div className="flex-1">
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">
                  <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/50">
                    <h2 className="font-bold text-gray-900 dark:text-white">
                      {viewCourse ? `${viewCourse.course_code} (Sec ${getSectionLabel(viewCourse.section_id)}) � Submissions` : 'Submissions'}
                    </h2>
                    <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">All student submissions for this assignment � Read-only view</p>
                  </div>
                  {isLoadingSubmissions
                    ? <div className="p-12 text-center text-gray-500 dark:text-gray-400 animate-pulse">Loading submissions...</div>
                    : viewAssignmentId === null
                      ? <div className="p-12 text-center text-gray-500 dark:text-gray-400 italic">Select a course and assignment.</div>
                      : viewSubmissions.length === 0
                        ? <div className="p-12 text-center"><div className="text-4xl mb-3">??</div><p className="text-gray-500 dark:text-gray-400">No submissions yet.</p></div>
                        : (
                          <div className="overflow-x-auto">
                            <table className="min-w-full text-sm">
                              <thead>
                                <tr className="border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/30">
                                  {['#', 'Student', 'Roll No.', 'Submitted At', 'Late?', 'Score', 'Graded By', 'File'].map(h => (
                                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{h}</th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                                {viewSubmissions.map(sub => (
                                  <tr key={sub.submission_id} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition">
                                    <td className="px-4 py-3 text-gray-400 text-xs">#{sub.submission_id}</td>
                                    <td className="px-4 py-3 font-medium text-gray-900 dark:text-white">{sub.student_name}</td>
                                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400">{sub.roll_number}</td>
                                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs">
                                      {sub.submitted_at ? new Date(sub.submitted_at).toLocaleString() : '�'}
                                    </td>
                                    <td className="px-4 py-3">
                                      {sub.is_late
                                        ? <span className="px-2 py-0.5 rounded-full bg-orange-100 dark:bg-orange-900/40 text-orange-700 dark:text-orange-300 text-xs font-semibold">Late</span>
                                        : <span className="px-2 py-0.5 rounded-full bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300 text-xs">On time</span>
                                      }
                                    </td>
                                    <td className="px-4 py-3 text-gray-700 dark:text-gray-300">
                                      {sub.score !== null && sub.score !== undefined
                                        ? <span className="font-semibold">{sub.score}</span>
                                        : <span className="italic text-gray-400 text-xs">Not graded</span>
                                      }
                                    </td>
                                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs">
                                      {sub.graded_by || <span className="italic text-gray-400">�</span>}
                                    </td>
                                    <td className="px-4 py-3">
                                      <button
                                        onClick={() => {
                                          if (!sub.file_path) { return; }
                                          axios.get(`http://localhost:8000/api/ta/open-file?path=${encodeURIComponent(sub.file_path)}`)
                                            .catch(() => {});
                                        }}
                                        className="text-xs text-blue-600 dark:text-blue-400 hover:text-blue-800 font-semibold transition"
                                        title={sub.file_path}
                                      >Open File</button>
                                    </td>
                                  </tr>
                                ))}
                              </tbody>
                            </table>
                          </div>
                        )
                  }
                </div>
              </div>
            </div>
          )}

          {/* -- SIMILARITY REPORTS ----------------------------------------- */}
          {activeMenu === 'reports' && (
            <div className="flex flex-col lg:flex-row gap-6">
              <InstrLeftPanel courses={courses} viewCourse={viewCourse} onCourseSelect={setViewCourse}
                viewAssignments={viewAssignments} viewAssignmentId={viewAssignmentId}
                onAssignmentSelect={setViewAssignmentId} isLoadingAssignments={isLoadingAssignments} />
              <div className="flex-1">
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">
                  <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/50">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <h2 className="font-bold text-gray-900 dark:text-white">Similarity Reports</h2>
                        <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
                          Set threshold ? rows above it are flagged ?? � "View Report" opens highlighted diff � "Save" stores verdict in DB
                        </p>
                      </div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <label className="text-xs font-semibold text-gray-600 dark:text-gray-400 whitespace-nowrap">Threshold:</label>
                        <input
                          type="number" min="0" max="100" placeholder="e.g. 75"
                          className="w-20 px-2 py-1.5 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                          value={reportThreshold}
                          onChange={e => setReportThreshold(e.target.value)}
                          onKeyDown={e => e.key === 'Enter' && applyReportThreshold()}
                        />
                        <span className="text-xs text-gray-400">%</span>
                        <button onClick={applyReportThreshold}
                          className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold transition">
                          Apply
                        </button>
                        {reportThreshold !== '' && (
                          <button onClick={() => { setReportThreshold(''); applyReportThreshold(); }}
                            className="text-xs text-gray-400 hover:text-red-500 transition">? clear</button>
                        )}
                        {instrReports.length > 0 && (
                          <div className="flex gap-2">
                            <span className="px-2 py-1 rounded-full bg-red-100 dark:bg-red-900/30 text-red-700 dark:text-red-300 text-xs font-semibold">
                              ?? {instrReports.filter(r => r.is_flagged).length} Flagged
                            </span>
                            <span className="px-2 py-1 rounded-full bg-green-100 dark:bg-green-900/30 text-green-700 dark:text-green-300 text-xs font-semibold">
                              ? {instrReports.filter(r => !r.is_flagged).length} Clear
                            </span>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>

                  {isInstrReportsLoading
                    ? <div className="p-12 text-center text-gray-500 dark:text-gray-400 animate-pulse">Loading reports...</div>
                    : viewAssignmentId === null
                      ? <div className="p-12 text-center text-gray-500 dark:text-gray-400 italic">Select a course and assignment.</div>
                      : instrReports.length === 0
                        ? <div className="p-12 text-center"><div className="text-4xl mb-3">??</div><p className="text-gray-500 dark:text-gray-400">No similarity reports yet.</p></div>
                        : (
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
                                {instrReports.map(r => (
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
                                        {r.is_flagged ? '??' : '?'} {parseFloat(r.similarity_percentage).toFixed(1)}%
                                      </span>
                                    </td>
                                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400">
                                      {r.threshold_used != null ? `${r.threshold_used}%` : '�'}
                                    </td>
                                    <td className="px-4 py-3">
                                      {r.is_flagged
                                        ? <span className="px-2 py-0.5 rounded-full bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300 text-xs font-semibold">Flagged</span>
                                        : <span className="px-2 py-0.5 rounded-full bg-green-100 dark:bg-green-900/40 text-green-700 dark:text-green-300 text-xs">Clear</span>
                                      }
                                    </td>
                                    <td className="px-4 py-3 text-gray-500 dark:text-gray-400 text-xs">
                                      {r.compared_at ? new Date(r.compared_at).toLocaleString() : '�'}
                                    </td>
                                    <td className="px-4 py-3">
                                      <div className="flex items-center gap-3">
                                        <button
                                          onClick={() => openInstrReport(r)}
                                          disabled={openingReport[r.report_id]}
                                          className="text-xs font-semibold text-indigo-600 dark:text-indigo-400 hover:text-indigo-800 transition disabled:opacity-50"
                                        >
                                          {openingReport[r.report_id] ? 'Opening...' : 'View Report'}
                                        </button>
                                        <button
                                          onClick={() => saveInstrReport(r)}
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
                        )
                  }
                </div>
              </div>
            </div>
          )}

          {/* -- COLLUSION GRAPH --------------------------------------------- */}
          {activeMenu === 'graph' && (
            <div className="flex flex-col lg:flex-row gap-6">
              <InstrLeftPanel courses={courses} viewCourse={viewCourse} onCourseSelect={setViewCourse}
                viewAssignments={viewAssignments} viewAssignmentId={viewAssignmentId}
                onAssignmentSelect={setViewAssignmentId} isLoadingAssignments={isLoadingAssignments} />
              <div className="flex-1 min-w-0">
                <CollusionGraph assignmentId={viewAssignmentId} />
              </div>
            </div>
          )}

          {/* -- ASSIGN TA -------------------------------------------------- */}
          {activeMenu === 'ta' && (
            <Card>
              <CardHeader accent="indigo">
                Assign TA to Course Offering
                <span className="text-xs px-2 py-1 rounded-full bg-indigo-200 dark:bg-indigo-800 text-indigo-800 dark:text-indigo-200">Multiple allowed</span>
              </CardHeader>
              <form onSubmit={handleTASubmit} className="p-6 space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div><Label>Offering</Label>
                    <Select required value={taForm.offering_id} onChange={e => setTaForm({ ...taForm, offering_id: e.target.value })}>
                      {courses.map(c => <option key={c.id} value={c.id}>{c.course_code} - Sec {getSectionLabel(c.section_id)}</option>)}
                    </Select>
                  </div>
                  <div><Label>Teaching Assistant</Label>
                    <Select required value={taForm.ta_id} onChange={e => setTaForm({ ...taForm, ta_id: e.target.value })}>
                      {tas.map(ta => <option key={ta.ta_id} value={ta.ta_id}>{ta.name}</option>)}
                    </Select>
                  </div>
                  <div><Label>Group Target</Label>
                    <Input required placeholder="e.g. 1" value={taForm.group_no} onChange={e => setTaForm({ ...taForm, group_no: e.target.value })} />
                  </div>
                </div>
                <button type="submit" disabled={isSubmittingTA || courses.length === 0 || tas.length === 0}
                  className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm transition disabled:opacity-50">
                  {isSubmittingTA ? 'Assigning...' : 'Bind TA to Offering'}
                </button>
              </form>
            </Card>
          )}

          {/* -- STUDENT GROUPS --------------------------------------------- */}
          {activeMenu === 'students' && (
            <Card>
              <CardHeader accent="green">
                Assign Student Groups
                <span className="text-xs px-2 py-1 rounded-full bg-green-200 dark:bg-green-800 text-green-800 dark:text-green-200">{enrolledStudents.length} Enrolled</span>
              </CardHeader>
              {enrolledStudents.length === 0
                ? <div className="p-10 text-center text-gray-500 dark:text-gray-400 italic">No students enrolled yet.</div>
                : (
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="border-b border-gray-200 dark:border-gray-700">
                          {['Student', 'Roll No.', 'Course', 'Section', 'Group', 'Set Group', ''].map(h => (
                            <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase">{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                        {enrolledStudents.map(s => (
                          <tr key={s.enrollment_id} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition">
                            <td className="px-4 py-3 font-medium text-gray-900 dark:text-white">{s.student_name}</td>
                            <td className="px-4 py-3 text-gray-500 dark:text-gray-400">{s.roll_number}</td>
                            <td className="px-4 py-3 font-semibold text-blue-600 dark:text-blue-400">{s.course_code}</td>
                            <td className="px-4 py-3"><span className="px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-200 text-xs font-semibold">Sec {getSectionLabel(s.section_id)}</span></td>
                            <td className="px-4 py-3">
                              {s.group_no
                                ? <span className="px-2 py-0.5 rounded-full bg-purple-100 dark:bg-purple-900/40 text-purple-800 dark:text-purple-200 text-xs font-semibold">Group {s.group_no}</span>
                                : <span className="text-gray-400 text-xs italic">Unassigned</span>}
                            </td>
                            <td className="px-4 py-3">
                              <input type="number" placeholder="e.g. 1" className="w-20 px-2 py-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm"
                                value={groupForm[s.enrollment_id] || ''}
                                onChange={e => setGroupForm(p => ({ ...p, [s.enrollment_id]: e.target.value }))} />
                            </td>
                            <td className="px-4 py-3">
                              <button onClick={() => handleAssignStudentGroup(s.enrollment_id)} disabled={assigningGroupFor === s.enrollment_id}
                                className="px-3 py-1.5 rounded-lg bg-green-600 hover:bg-green-700 text-white text-xs font-bold transition disabled:opacity-50">
                                {assigningGroupFor === s.enrollment_id ? '...' : 'Set'}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              }
            </Card>
          )}

          {/* -- TA GROUPS -------------------------------------------------- */}
          {activeMenu === 'tagroups' && (
            <Card>
              <CardHeader accent="violet">
                Assign TA Groups
                <span className="text-xs px-2 py-1 rounded-full bg-violet-200 dark:bg-violet-800 text-violet-800 dark:text-violet-200">{taAssignments.length} TAs</span>
              </CardHeader>
              {taAssignments.length === 0
                ? <div className="p-10 text-center text-gray-500 dark:text-gray-400 italic">No TA assignments found.</div>
                : (
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="border-b border-gray-200 dark:border-gray-700">
                          {['TA Name', 'Course', 'Section', 'Group', 'Set Group', ''].map(h => (
                            <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase">{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                        {taAssignments.map(ta => (
                          <tr key={ta.ta_assignment_id} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition">
                            <td className="px-4 py-3 font-medium text-gray-900 dark:text-white">{ta.ta_name}</td>
                            <td className="px-4 py-3 font-semibold text-blue-600 dark:text-blue-400">{ta.course_code}</td>
                            <td className="px-4 py-3"><span className="px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-800 dark:text-blue-200 text-xs font-semibold">Sec {getSectionLabel(ta.section_id)}</span></td>
                            <td className="px-4 py-3">
                              {ta.group_no
                                ? <span className="px-2 py-0.5 rounded-full bg-violet-100 dark:bg-violet-900/40 text-violet-800 dark:text-violet-200 text-xs font-semibold">Group {ta.group_no}</span>
                                : <span className="text-gray-400 text-xs italic">Unassigned</span>}
                            </td>
                            <td className="px-4 py-3">
                              <input type="number" placeholder="e.g. 1" className="w-20 px-2 py-1 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm"
                                value={taGroupForm[ta.ta_assignment_id] || ''}
                                onChange={e => setTaGroupForm(p => ({ ...p, [ta.ta_assignment_id]: e.target.value }))} />
                            </td>
                            <td className="px-4 py-3">
                              <button onClick={() => handleAssignTAGroup(ta.ta_assignment_id)} disabled={assigningTAGroupFor === ta.ta_assignment_id}
                                className="px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-700 text-white text-xs font-bold transition disabled:opacity-50">
                                {assigningTAGroupFor === ta.ta_assignment_id ? '...' : 'Set'}
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )
              }
            </Card>
          )}

          {/* ── SQL Queries ── */}
          {activeMenu === 'queries' && (
            <div className="max-w-7xl mx-auto">
              <SqlQueryPanel role="instructor" />
            </div>
          )}

        </div>
      </main>

      {reportOpen && reportSub && (
        <ReportViewer isOpen={reportOpen} submission={reportSub} role="instructor" onClose={() => { setReportOpen(false); setReportSub(null); }} />
      )}
    </div>
  );
};

export default InstructorDashboard;
