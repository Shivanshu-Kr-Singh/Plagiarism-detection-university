import React, { useState, useEffect } from 'react';
import { useToast } from '../components/Toast';
import Sidebar from '../components/Sidebar';
import SqlQueryPanel from '../components/SqlQueryPanel';
import axios from 'axios';

const getSectionLabel = (id) => ({ 1: 'A', 2: 'B', 3: 'C', 4: 'D' }[id] || id || '—');

const MENU = [
  { id: 'users',     label: 'Create User',          icon: '👤' },
  { id: 'courses',   label: 'Manage Courses',        icon: '📚' },
  { id: 'pending',   label: 'Pending Enrollments',   icon: '⏳' },
  { id: 'ta',        label: 'Assign TA to Section',  icon: '🎓' },
  { id: 'queries',   label: 'SQL Queries',           icon: '🗄️' },
];

/* ── Reusable card wrapper ── */
const Card = ({ children, className = '' }) => (
  <div className={`bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 shadow-sm ${className}`}>
    {children}
  </div>
);

const CardHeader = ({ children, accent = 'blue' }) => {
  const colors = {
    blue:   'bg-blue-50 dark:bg-blue-900/20 border-blue-200 dark:border-blue-800 text-blue-900 dark:text-blue-100',
    teal:   'bg-teal-50 dark:bg-teal-900/20 border-teal-200 dark:border-teal-800 text-teal-900 dark:text-teal-100',
    orange: 'bg-orange-50 dark:bg-orange-900/20 border-orange-200 dark:border-orange-800 text-orange-900 dark:text-orange-100',
    indigo: 'bg-indigo-50 dark:bg-indigo-900/20 border-indigo-200 dark:border-indigo-800 text-indigo-900 dark:text-indigo-100',
    gray:   'bg-gray-50 dark:bg-gray-700/50 border-gray-200 dark:border-gray-600 text-gray-900 dark:text-gray-100',
  };
  return (
    <div className={`px-6 py-4 border-b font-semibold text-base flex items-center justify-between rounded-t-2xl ${colors[accent]}`}>
      {children}
    </div>
  );
};

const Label = ({ children }) => (
  <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">{children}</label>
);

const Input = ({ ...props }) => (
  <input
    {...props}
    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 transition placeholder-gray-400 dark:placeholder-gray-500"
  />
);

const Select = ({ children, ...props }) => (
  <select
    {...props}
    className="w-full px-3 py-2 rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-700 text-gray-900 dark:text-white text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 transition"
  >
    {children}
  </select>
);

const Btn = ({ children, variant = 'primary', className = '', ...props }) => {
  const variants = {
    primary: 'bg-blue-600 hover:bg-blue-700 text-white shadow-sm',
    teal:    'bg-teal-600 hover:bg-teal-700 text-white shadow-sm',
    orange:  'bg-orange-500 hover:bg-orange-600 text-white shadow-sm',
    indigo:  'bg-indigo-600 hover:bg-indigo-700 text-white shadow-sm',
    dark:    'bg-gray-800 dark:bg-gray-700 hover:bg-gray-900 dark:hover:bg-gray-600 text-white shadow-sm',
  };
  return (
    <button
      {...props}
      className={`px-4 py-2 rounded-lg text-sm font-semibold transition disabled:opacity-50 disabled:cursor-not-allowed ${variants[variant]} ${className}`}
    >
      {children}
    </button>
  );
};

const AdminDashboard = () => {
  const { showToast } = useToast();
  const [activeMenu, setActiveMenu] = useState('users');

  const [isSubmittingUser, setIsSubmittingUser]       = useState(false);
  const [isSubmittingCourse, setIsSubmittingCourse]   = useState(false);
  const [isSubmittingOffering, setIsSubmittingOffering] = useState(false);
  const [assigningSectionFor, setAssigningSectionFor] = useState(null);
  const [assigningTASection, setAssigningTASection]   = useState(false);

  const [instructors, setInstructors] = useState([]);
  const [courses, setCourses]         = useState([]);
  const [offerings, setOfferings]     = useState([]);
  const [tas, setTas]                 = useState([]);
  const [pendingEnrollments, setPendingEnrollments] = useState([]);

  const [userForm, setUserForm] = useState({
    username: '', password: '', role: 'Student',
    name: '', email: '', department: '', branch: '',
    program: '', batch: '', current_year: '', roll_number: ''
  });
  const [courseForm, setCourseForm]     = useState({ code: '', name: '', department: 'Computer Science' });
  const [offeringForm, setOfferingForm] = useState({ course_id: '', section_id: '1', academic_year: '2026-27', semester: 'Spring', instructor_id: '' });
  const [taSectionForm, setTaSectionForm] = useState({ ta_id: '', offering_id: '' });
  const [sectionAssignForm, setSectionAssignForm] = useState({});

  // Refresh TAs list whenever the TA assignment tab is opened
  const handleMenuSelect = async (id) => {
    setActiveMenu(id);
    if (id === 'ta') {
      try {
        const tasRes = await axios.get('http://localhost:8000/api/admin/tas');
        const newTas = tasRes.data.tas || [];
        setTas(newTas);
        if (newTas.length > 0)
          setTaSectionForm(p => ({ ...p, ta_id: p.ta_id || newTas[0].ta_id }));
      } catch (_) {}
    }
  };

  useEffect(() => {
    const load = async () => {
      try {
        const [coursesRes, offeringsRes, tasRes, pendingRes] = await Promise.all([
          axios.get('http://localhost:8000/api/admin/courses'),
          axios.get('http://localhost:8000/api/admin/offerings'),
          axios.get('http://localhost:8000/api/admin/tas'),
          axios.get('http://localhost:8000/api/admin/pending-enrollments'),
        ]);
        setCourses(coursesRes.data.courses || []);
        setOfferings(offeringsRes.data.offerings || []);
        setTas(tasRes.data.tas || []);
        setPendingEnrollments(pendingRes.data.enrollments || []);
        if (coursesRes.data.courses?.length > 0)
          setOfferingForm(p => ({ ...p, course_id: coursesRes.data.courses[0].course_id }));
        if (offeringsRes.data.offerings?.length > 0)
          setTaSectionForm(p => ({ ...p, offering_id: offeringsRes.data.offerings[0].offering_id }));
        if (tasRes.data.tas?.length > 0)
          setTaSectionForm(p => ({ ...p, ta_id: tasRes.data.tas[0].ta_id }));
      } catch (_) {}
    };
    load();
  }, []);

  const refreshPending = async () => {
    const res = await axios.get('http://localhost:8000/api/admin/pending-enrollments');
    setPendingEnrollments(res.data.enrollments || []);
  };

  const handleUserSubmit = async (e) => {
    e.preventDefault(); setIsSubmittingUser(true);
    try {
      const payload = {
        username: userForm.username, password: userForm.password, role: userForm.role,
        name: userForm.name, email: userForm.email,
        department: userForm.department || undefined, branch: userForm.branch || undefined,
        program: userForm.program || undefined,
        batch: userForm.batch ? parseInt(userForm.batch) : undefined,
        current_year: userForm.current_year ? parseInt(userForm.current_year) : undefined,
        roll_number: userForm.roll_number || undefined
      };
      const res = await axios.post('http://localhost:8000/api/admin/create-user', payload);
      showToast(res.data.message || `User created as ${userForm.role}`, 'success');
      setUserForm({ username: '', password: '', role: 'Student', name: '', email: '', department: '', branch: '', program: '', batch: '', current_year: '', roll_number: '' });

      // Refresh relevant dropdowns after user creation
      if (userForm.role === 'TA') {
        const tasRes = await axios.get('http://localhost:8000/api/admin/tas');
        const newTas = tasRes.data.tas || [];
        setTas(newTas);
        if (newTas.length > 0)
          setTaSectionForm(p => ({ ...p, ta_id: newTas[newTas.length - 1].ta_id }));
        showToast('TA list refreshed — new TA is now available in the assignment dropdown.', 'success');
      }
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to create user.', 'error');
    } finally { setIsSubmittingUser(false); }
  };

  const handleCourseSubmit = async (e) => {
    e.preventDefault(); setIsSubmittingCourse(true);
    try {
      const res = await axios.post('http://localhost:8000/api/admin/create-course', {
        course_code: courseForm.code, course_name: courseForm.name, department: courseForm.department
      });
      showToast(`Course ${courseForm.code} created!`, 'success');
      setCourseForm({ code: '', name: '', department: 'Computer Science' });
      const cRes = await axios.get('http://localhost:8000/api/admin/courses');
      setCourses(cRes.data.courses || []);
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to create course.', 'error');
    } finally { setIsSubmittingCourse(false); }
  };

  const handleOfferingSubmit = async (e) => {
    e.preventDefault(); setIsSubmittingOffering(true);
    try {
      const res = await axios.post('http://localhost:8000/api/admin/create-offering', {
        course_id: parseInt(offeringForm.course_id), section_id: parseInt(offeringForm.section_id),
        academic_year: offeringForm.academic_year, semester: offeringForm.semester,
        instructor_id: parseInt(offeringForm.instructor_id)
      });
      showToast(`Offering created! ID: ${res.data.offering_id}`, 'success');
      const oRes = await axios.get('http://localhost:8000/api/admin/offerings');
      setOfferings(oRes.data.offerings || []);
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to create offering.', 'error');
    } finally { setIsSubmittingOffering(false); }
  };

  const handleAssignStudentSection = async (enrollmentId) => {
    const selectedOfferingId = sectionAssignForm[enrollmentId];
    if (!selectedOfferingId) { showToast('Please select a section first.', 'error'); return; }
    setAssigningSectionFor(enrollmentId);
    try {
      await axios.put('http://localhost:8000/api/admin/assign-student-section', {
        enrollment_id: enrollmentId, offering_id: parseInt(selectedOfferingId)
      });
      showToast('Student assigned to section!', 'success');
      await refreshPending();
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to assign section.', 'error');
    } finally { setAssigningSectionFor(null); }
  };

  const handleAssignTASection = async (e) => {
    e.preventDefault(); setAssigningTASection(true);
    try {
      await axios.post('http://localhost:8000/api/admin/assign-ta-section', {
        ta_id: parseInt(taSectionForm.ta_id), offering_id: parseInt(taSectionForm.offering_id)
      });
      showToast('TA assigned to section!', 'success');
    } catch (err) {
      showToast(err.response?.data?.detail || 'Failed to assign TA.', 'error');
    } finally { setAssigningTASection(false); }
  };

  const renderRoleFields = () => (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4">
        <div><Label>Full Name</Label><Input required value={userForm.name} onChange={e => setUserForm({ ...userForm, name: e.target.value })} /></div>
        <div><Label>Email</Label><Input type="email" required value={userForm.email} onChange={e => setUserForm({ ...userForm, email: e.target.value })} /></div>
      </div>
      {userForm.role === 'Instructor' && (
        <div><Label>Department</Label><Input required value={userForm.department} onChange={e => setUserForm({ ...userForm, department: e.target.value })} /></div>
      )}
      {userForm.role === 'TA' && (
        <div className="grid grid-cols-2 gap-4">
          <div><Label>Branch</Label><Input required value={userForm.branch} onChange={e => setUserForm({ ...userForm, branch: e.target.value })} /></div>
          <div><Label>Program</Label><Input required placeholder="e.g. M.Tech" value={userForm.program} onChange={e => setUserForm({ ...userForm, program: e.target.value })} /></div>
        </div>
      )}
      {userForm.role === 'Student' && (
        <div className="grid grid-cols-2 gap-4">
          <div><Label>Roll Number</Label><Input required value={userForm.roll_number} onChange={e => setUserForm({ ...userForm, roll_number: e.target.value })} /></div>
          <div><Label>Branch</Label><Input required value={userForm.branch} onChange={e => setUserForm({ ...userForm, branch: e.target.value })} /></div>
          <div><Label>Batch Year</Label><Input type="number" required placeholder="2024" value={userForm.batch} onChange={e => setUserForm({ ...userForm, batch: e.target.value })} /></div>
          <div><Label>Current Year (1–4)</Label><Input type="number" required min="1" max="4" value={userForm.current_year} onChange={e => setUserForm({ ...userForm, current_year: e.target.value })} /></div>
        </div>
      )}
    </div>
  );

  return (
    <div className="min-h-screen bg-gray-50 dark:bg-gray-950 transition-colors duration-200">
      <Sidebar title="Admin Portal" menuItems={MENU} activeItem={activeMenu} onSelect={handleMenuSelect} role="Admin" />

      <main className="pt-16">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">

          {/* Page title */}
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white">
              {MENU.find(m => m.id === activeMenu)?.icon} {MENU.find(m => m.id === activeMenu)?.label}
            </h1>
            <p className="text-sm text-gray-500 dark:text-gray-400 mt-1">Admin Portal — University LMS</p>
          </div>

          {/* ── Create User ── */}
          {activeMenu === 'users' && (
            <Card>
              <CardHeader accent="blue">
                Create New User
                <span className="text-xs px-2 py-1 rounded-full bg-purple-100 dark:bg-purple-900/40 text-purple-700 dark:text-purple-300 font-medium">Relational Cascade</span>
              </CardHeader>
              <form onSubmit={handleUserSubmit} className="p-6 space-y-5">
                <div className="grid grid-cols-2 gap-4">
                  <div><Label>System Username</Label><Input required value={userForm.username} onChange={e => setUserForm({ ...userForm, username: e.target.value })} /></div>
                  <div><Label>Temporary Password</Label><Input type="password" required value={userForm.password} onChange={e => setUserForm({ ...userForm, password: e.target.value })} /></div>
                </div>
                <div>
                  <Label>Role</Label>
                  <Select value={userForm.role} onChange={e => setUserForm({ ...userForm, role: e.target.value })}>
                    <option>Instructor</option><option>TA</option><option>Student</option><option>Admin</option>
                  </Select>
                </div>
                {renderRoleFields()}
                <Btn type="submit" disabled={isSubmittingUser} className="w-full py-2.5 mt-2">
                  {isSubmittingUser ? 'Creating...' : `Provision New ${userForm.role}`}
                </Btn>
              </form>
            </Card>
          )}

          {/* ── Manage Courses ── */}
          {activeMenu === 'courses' && (
            <div className="space-y-6">
              <Card>
                <CardHeader accent="gray">
                  Create Generic Course
                  <span className="text-xs px-2 py-1 rounded-full bg-gray-200 dark:bg-gray-600 text-gray-700 dark:text-gray-300">Step 1</span>
                </CardHeader>
                <form onSubmit={handleCourseSubmit} className="p-6 space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div><Label>Course Code</Label><Input required placeholder="e.g. CSE202" value={courseForm.code} onChange={e => setCourseForm({ ...courseForm, code: e.target.value })} /></div>
                    <div><Label>Course Name</Label><Input required placeholder="e.g. Database Systems" value={courseForm.name} onChange={e => setCourseForm({ ...courseForm, name: e.target.value })} /></div>
                  </div>
                  <div><Label>Department</Label><Input required value={courseForm.department} onChange={e => setCourseForm({ ...courseForm, department: e.target.value })} /></div>
                  <Btn type="submit" variant="dark" disabled={isSubmittingCourse} className="w-full py-2.5">
                    {isSubmittingCourse ? 'Creating...' : 'Initialize Course'}
                  </Btn>
                </form>
              </Card>

              <Card>
                <CardHeader accent="teal">
                  Bind Offering & Instructor
                  <span className="text-xs px-2 py-1 rounded-full bg-teal-200 dark:bg-teal-800 text-teal-800 dark:text-teal-200">Step 2</span>
                </CardHeader>
                <form onSubmit={handleOfferingSubmit} className="p-6 space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div>
                      <Label>Course</Label>
                      <Select required value={offeringForm.course_id} onChange={e => setOfferingForm({ ...offeringForm, course_id: e.target.value })}>
                        {courses.map(c => <option key={c.course_id} value={c.course_id}>{c.course_code} — {c.course_name}</option>)}
                      </Select>
                    </div>
                    <div>
                      <Label>Section</Label>
                      <Select required value={offeringForm.section_id} onChange={e => setOfferingForm({ ...offeringForm, section_id: e.target.value })}>
                        <option value="1">Section A</option><option value="2">Section B</option>
                        <option value="3">Section C</option><option value="4">Section D</option>
                      </Select>
                    </div>
                    <div><Label>Academic Year</Label><Input required value={offeringForm.academic_year} onChange={e => setOfferingForm({ ...offeringForm, academic_year: e.target.value })} /></div>
                    <div>
                      <Label>Semester</Label>
                      <Select required value={offeringForm.semester} onChange={e => setOfferingForm({ ...offeringForm, semester: e.target.value })}>
                        <option>Spring</option><option>Fall</option><option>Summer</option>
                      </Select>
                    </div>
                  </div>
                  <div><Label>Lead Instructor ID</Label><Input type="number" required placeholder="Instructor ID" value={offeringForm.instructor_id} onChange={e => setOfferingForm({ ...offeringForm, instructor_id: e.target.value })} /></div>
                  <Btn type="submit" variant="teal" disabled={isSubmittingOffering} className="w-full py-2.5">
                    {isSubmittingOffering ? 'Binding...' : 'Dispatch Course Offering'}
                  </Btn>
                </form>
              </Card>
            </div>
          )}

          {/* ── Pending Enrollments ── */}
          {activeMenu === 'pending' && (
            <Card>
              <CardHeader accent="orange">
                Pending Student Section Assignments
                {pendingEnrollments.length > 0 && (
                  <span className="text-xs px-3 py-1 rounded-full bg-orange-500 text-white font-bold">{pendingEnrollments.length} Pending</span>
                )}
              </CardHeader>
              <div className="p-6">
                {pendingEnrollments.length === 0 ? (
                  <div className="text-center py-12">
                    <div className="text-4xl mb-3">✅</div>
                    <p className="text-gray-500 dark:text-gray-400 font-medium">All enrollments are assigned.</p>
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="border-b border-gray-200 dark:border-gray-700">
                          {['Student', 'Roll No.', 'Course', 'Assign Section', 'Action'].map(h => (
                            <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-gray-500 dark:text-gray-400 uppercase tracking-wider">{h}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100 dark:divide-gray-700">
                        {pendingEnrollments.map(enroll => (
                          <tr key={enroll.enrollment_id} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition">
                            <td className="px-4 py-3 font-medium text-gray-900 dark:text-white">{enroll.student_name}</td>
                            <td className="px-4 py-3 text-gray-500 dark:text-gray-400">{enroll.roll_number}</td>
                            <td className="px-4 py-3">
                              <span className="font-semibold text-blue-600 dark:text-blue-400">{enroll.course_code}</span>
                              <span className="text-gray-500 dark:text-gray-400 ml-1 text-xs">{enroll.course_name}</span>
                            </td>
                            <td className="px-4 py-3">
                              <Select
                                value={sectionAssignForm[enroll.enrollment_id] || ''}
                                onChange={e => setSectionAssignForm(p => ({ ...p, [enroll.enrollment_id]: e.target.value }))}
                              >
                                <option value="">Select section...</option>
                                {offerings.filter(o => o.course_code === enroll.course_code).map(o => (
                                  <option key={o.offering_id} value={o.offering_id}>
                                    Section {getSectionLabel(o.section_id)} — {o.instructor_name}
                                  </option>
                                ))}
                              </Select>
                            </td>
                            <td className="px-4 py-3">
                              <Btn
                                variant="orange"
                                onClick={() => handleAssignStudentSection(enroll.enrollment_id)}
                                disabled={assigningSectionFor === enroll.enrollment_id || !sectionAssignForm[enroll.enrollment_id]}
                              >
                                {assigningSectionFor === enroll.enrollment_id ? '...' : 'Assign'}
                              </Btn>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </Card>
          )}

          {/* ── Assign TA ── */}
          {activeMenu === 'ta' && (
            <Card>
              <CardHeader accent="indigo">
                Assign TA to Course Section
                <span className="text-xs px-2 py-1 rounded-full bg-indigo-200 dark:bg-indigo-800 text-indigo-800 dark:text-indigo-200">Multiple sections allowed</span>
              </CardHeader>
              <form onSubmit={handleAssignTASection} className="p-6 space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <Label>Teaching Assistant</Label>
                    <Select required value={taSectionForm.ta_id} onChange={e => setTaSectionForm({ ...taSectionForm, ta_id: e.target.value })}>
                      {tas.map(ta => <option key={ta.ta_id} value={ta.ta_id}>{ta.name} ({ta.email})</option>)}
                    </Select>
                  </div>
                  <div>
                    <Label>Course Section</Label>
                    <Select required value={taSectionForm.offering_id} onChange={e => setTaSectionForm({ ...taSectionForm, offering_id: e.target.value })}>
                      {offerings.map(o => (
                        <option key={o.offering_id} value={o.offering_id}>
                          {o.course_code} — Section {getSectionLabel(o.section_id)} ({o.instructor_name})
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>
                <Btn type="submit" variant="indigo" disabled={assigningTASection || tas.length === 0 || offerings.length === 0} className="w-full py-2.5">
                  {assigningTASection ? 'Assigning...' : 'Assign TA → Section'}
                </Btn>
              </form>
            </Card>
          )}

          {/* ── SQL Queries ── */}
          {activeMenu === 'queries' && (
            <div className="max-w-7xl mx-auto">
              <SqlQueryPanel role="admin" />
            </div>
          )}

        </div>
      </main>
    </div>
  );
};

export default AdminDashboard;
