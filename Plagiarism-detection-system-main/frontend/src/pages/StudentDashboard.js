import React, { useState, useEffect } from 'react';
import { useToast } from '../components/Toast';
import Sidebar from '../components/Sidebar';
import SqlQueryPanel from '../components/SqlQueryPanel';
import axios from 'axios';

const getSectionLabel = (id) => ({ 1: 'A', 2: 'B', 3: 'C', 4: 'D' }[id] || id || '—');

const MENU = [
  { id: 'courses',   label: 'My Courses',      icon: '📖' },
  { id: 'browse',    label: 'Browse Courses',   icon: '🔍' },
  { id: 'queries',   label: 'SQL Queries',      icon: '🗄️' },
];

const StudentDashboard = () => {
  const { showToast } = useToast();
  const [activeMenu, setActiveMenu] = useState('courses');
  const [activeCourse, setActiveCourse] = useState(null);

  const [availableCourses, setAvailableCourses]   = useState([]);
  const [registeredCourses, setRegisteredCourses] = useState([]);
  const [assignments, setAssignments]             = useState([]);
  const [uploadState, setUploadState]             = useState({});
  const [isLoading, setIsLoading]                 = useState(true);
  const [registeringId, setRegisteringId]         = useState(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const userId = localStorage.getItem('user_id');
        const [regRes, availRes] = await Promise.all([
          axios.get(`http://localhost:8000/api/student/courses/registered?student_id=${userId}`),
          axios.get(`http://localhost:8000/api/student/courses/available?student_id=${userId}`),
        ]);
        setRegisteredCourses(regRes.data.courses || []);
        setAvailableCourses(availRes.data.courses || []);
      } catch (_) { showToast('Failed to load courses.', 'error'); }
      finally { setIsLoading(false); }
    };
    fetchData();
  }, []);

  useEffect(() => {
    const fetchAssignments = async () => {
      if (!activeCourse?.offering_id) return;
      try {
        const userId = localStorage.getItem('user_id');
        const res = await axios.get(`http://localhost:8000/api/student/assignments/${activeCourse.offering_id}?student_id=${userId}`);
        setAssignments(res.data.assignments || []);
      } catch (_) { showToast('Failed to load assignments.', 'error'); }
    };
    fetchAssignments();
  }, [activeCourse]);

  const handleRegister = async (course) => {
    setRegisteringId(course.id);
    try {
      const res = await axios.post('http://localhost:8000/api/student/enroll', {
        course_id: course.id, user_id: parseInt(localStorage.getItem('user_id'))
      });
      showToast(res.data.message || `Registered for ${course.course_name}`, 'success');
      setAvailableCourses(p => p.filter(c => c.id !== course.id));
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to register.', 'error');
    } finally { setRegisteringId(null); }
  };

  const handleFileUpload = async (e, assignmentId) => {
    e.preventDefault();
    setUploadState(p => ({ ...p, [assignmentId]: 'uploading' }));
    const formData = new FormData();
    formData.append('assignment_id', assignmentId);
    formData.append('student_id', localStorage.getItem('user_id'));
    const fileInput = e.target.querySelector('input[type="file"]');
    if (!fileInput?.files[0]) {
      showToast('Please select a file.', 'error');
      setUploadState(p => ({ ...p, [assignmentId]: 'idle' }));
      return;
    }
    formData.append('file', fileInput.files[0]);
    try {
      const res = await axios.post('http://localhost:8000/api/student/submit', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      showToast(res.data.message || 'Submission uploaded!', 'success');
      setAssignments(p => p.map(a => a.id === assignmentId ? { ...a, status: 'Submitted' } : a));
    } catch (err) {
      showToast(err.response?.data?.detail || 'Upload failed.', 'error');
    } finally { setUploadState(p => ({ ...p, [assignmentId]: 'done' })); }
  };

  if (isLoading) return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 flex items-center justify-center">
      <div className="text-gray-500 dark:text-gray-400 animate-pulse text-lg">Loading dashboard...</div>
    </div>
  );

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 transition-colors duration-200">
      <Sidebar title="Student Portal" menuItems={MENU} activeItem={activeMenu}
        onSelect={(id) => { setActiveMenu(id); setActiveCourse(null); }} role="Student" />

      <main className="pt-16">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-8">

          {/* ── Browse Courses ── */}
          {activeMenu === 'browse' && (
            <div>
              <div className="mb-6">
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">🔍 Browse Courses</h1>
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">Register interest — admin will assign you to a section.</p>
              </div>
              {availableCourses.length === 0 ? (
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-12 text-center">
                  <div className="text-4xl mb-3">🎓</div>
                  <p className="text-gray-500 dark:text-gray-400 font-medium">No courses available for registration.</p>
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {availableCourses.map(course => (
                    <div key={course.id} className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-5 hover:shadow-md transition-shadow">
                      <span className="text-xs font-bold text-blue-600 dark:text-blue-400 uppercase tracking-wider">{course.course_code}</span>
                      <h3 className="font-bold text-base text-gray-900 dark:text-white mt-1 mb-4">{course.name}</h3>
                      <button
                        onClick={() => handleRegister(course)}
                        disabled={registeringId === course.id}
                        className="w-full py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm transition disabled:opacity-50"
                      >
                        {registeringId === course.id ? 'Submitting...' : 'Register Interest'}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ── My Courses ── */}
          {activeMenu === 'courses' && !activeCourse && (
            <div>
              <div className="mb-6">
                <h1 className="text-2xl font-bold text-gray-900 dark:text-white">📖 My Courses</h1>
                <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">Click a course to view assignments and submit work.</p>
              </div>
              {registeredCourses.length === 0 ? (
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-12 text-center">
                  <div className="text-4xl mb-3">📭</div>
                  <p className="text-gray-500 dark:text-gray-400 font-medium">You're not enrolled in any courses yet.</p>
                  <button onClick={() => setActiveMenu('browse')} className="mt-4 px-4 py-2 rounded-xl bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700 transition">
                    Browse Courses
                  </button>
                </div>
              ) : (
                <div className="space-y-3">
                  {registeredCourses.map(course => {
                    const isPending = course.status === 'Pending';
                    return (
                      <div
                        key={course.enrollment_id}
                        onClick={() => !isPending && setActiveCourse(course)}
                        className={`bg-white dark:bg-gray-800 rounded-2xl border p-5 flex items-center justify-between transition-all
                          ${isPending
                            ? 'border-yellow-200 dark:border-yellow-800 cursor-default'
                            : 'border-gray-200 dark:border-gray-700 hover:border-blue-400 dark:hover:border-blue-500 hover:shadow-md cursor-pointer'
                          }`}
                      >
                        <div className="flex-1">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-bold text-blue-600 dark:text-blue-400">{course.course_code}</span>
                            <span className="font-medium text-gray-900 dark:text-white">{course.name}</span>
                            {isPending ? (
                              <span className="text-xs px-2 py-0.5 rounded-full bg-yellow-100 dark:bg-yellow-900/40 text-yellow-800 dark:text-yellow-200 font-semibold">
                                ⏳ Pending Section
                              </span>
                            ) : (
                              <span className="text-xs px-2 py-0.5 rounded-full bg-green-100 dark:bg-green-900/40 text-green-800 dark:text-green-200 font-semibold">
                                Section {getSectionLabel(course.section_id)}
                              </span>
                            )}
                            {course.group_no && (
                              <span className="text-xs px-2 py-0.5 rounded-full bg-purple-100 dark:bg-purple-900/40 text-purple-800 dark:text-purple-200 font-semibold">
                                Group {course.group_no}
                              </span>
                            )}
                          </div>
                          <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">
                            Instructor: {course.instructor || 'TBD'}
                          </p>
                        </div>
                        {!isPending && (
                          <svg className="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
                          </svg>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {/* ── Assignments View ── */}
          {activeMenu === 'courses' && activeCourse && (
            <div>
              <div className="flex items-center gap-3 mb-6">
                <button
                  onClick={() => setActiveCourse(null)}
                  className="p-2 rounded-xl bg-white dark:bg-gray-800 border border-gray-200 dark:border-gray-700 text-gray-500 dark:text-gray-400 hover:bg-gray-50 dark:hover:bg-gray-700 transition"
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
                  </svg>
                </button>
                <div>
                  <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
                    {activeCourse.course_code} — Section {getSectionLabel(activeCourse.section_id)}
                  </h1>
                  {activeCourse.group_no && (
                    <p className="text-sm text-purple-600 dark:text-purple-400 font-semibold">Group {activeCourse.group_no}</p>
                  )}
                </div>
              </div>

              {assignments.length === 0 ? (
                <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 p-12 text-center">
                  <div className="text-4xl mb-3">📋</div>
                  <p className="text-gray-500 dark:text-gray-400">No assignments posted yet.</p>
                </div>
              ) : (
                <div className="space-y-4">
                  {assignments.map(assignment => (
                    <div key={assignment.id} className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 overflow-hidden shadow-sm">
                      <div className="px-6 py-4 border-b border-gray-100 dark:border-gray-700 flex justify-between items-center bg-gray-50 dark:bg-gray-700/50">
                        <h3 className="font-bold text-gray-900 dark:text-white">{assignment.title}</h3>
                        {assignment.status === 'Submitted' ? (
                          <span className="px-3 py-1 rounded-full bg-green-100 dark:bg-green-900/40 text-green-800 dark:text-green-200 text-xs font-bold">
                            {assignment.grade ? `Graded: ${assignment.grade}/100` : '✓ Submitted'}
                          </span>
                        ) : (
                          <span className="px-3 py-1 rounded-full bg-yellow-100 dark:bg-yellow-900/40 text-yellow-800 dark:text-yellow-200 text-xs font-bold">
                            Pending
                          </span>
                        )}
                      </div>
                      <div className="p-6">
                        <p className="text-sm font-semibold text-red-500 dark:text-red-400 mb-4">
                          Due: {assignment.deadline || assignment.dueDate}
                        </p>
                        {assignment.status === 'Pending' ? (
                          <form onSubmit={(e) => handleFileUpload(e, assignment.id)} className="flex flex-col sm:flex-row items-end gap-4">
                            <div className="flex-1 w-full">
                              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                                Upload File (.zip, .py, .java, .pdf, .docx)
                              </label>
                              <input
                                type="file" name="file" required
                                className="block w-full text-sm text-gray-500 dark:text-gray-400
                                  file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0
                                  file:text-sm file:font-semibold file:bg-blue-50 dark:file:bg-blue-900/30
                                  file:text-blue-700 dark:file:text-blue-300 hover:file:bg-blue-100 dark:hover:file:bg-blue-900/50 transition"
                              />
                            </div>
                            <button
                              type="submit"
                              disabled={uploadState[assignment.id] === 'uploading'}
                              className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-semibold text-sm transition disabled:opacity-50 whitespace-nowrap"
                            >
                              {uploadState[assignment.id] === 'uploading' ? 'Uploading...' : 'Submit Work'}
                            </button>
                          </form>
                        ) : (
                          <div className="flex items-center gap-2 text-sm text-green-700 dark:text-green-400 bg-green-50 dark:bg-green-900/20 rounded-xl px-4 py-3">
                            <svg className="w-5 h-5 flex-shrink-0" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                              <path strokeLinecap="round" strokeLinejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                            </svg>
                            Submission received. ML plagiarism check is running in the background.
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* ── SQL Queries ── */}
          {activeMenu === 'queries' && (
            <div className="max-w-7xl mx-auto">
              <SqlQueryPanel role="student" />
            </div>
          )}

        </div>
      </main>
    </div>
  );
};

export default StudentDashboard;
