import React from 'react';
import { BrowserRouter, HashRouter, Routes, Route, Navigate } from 'react-router-dom';
import { STATIC_DEMO } from './config';
import { ToastProvider } from './components/Toast';
import { ThemeProvider } from './context/ThemeContext';
import Login from './pages/Login';
import AdminDashboard from './pages/AdminDashboard';
import InstructorDashboard from './pages/InstructorDashboard';
import TADashboard from './pages/TADashboard';
import StudentDashboard from './pages/StudentDashboard';

// A plain file host cannot rewrite unknown paths to index.html, so the static demo routes with "#/".
const Router = STATIC_DEMO ? HashRouter : BrowserRouter;

// UX guard only: it keeps users out of dashboards that are not theirs. The real
// enforcement happens on the server, where every API router checks the JWT's role.
const ProtectedRoute = ({ role, children }) => {
  const token = localStorage.getItem('access_token');
  const userRole = (localStorage.getItem('role') || '').toLowerCase();
  if (!token || userRole !== role) {
    return <Navigate to="/login" replace />;
  }
  return children;
};

function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <Router>
          <Routes>
            <Route path="/" element={<Navigate to="/login" replace />} />
            <Route path="/login" element={<Login />} />
            <Route path="/admin" element={<ProtectedRoute role="admin"><AdminDashboard /></ProtectedRoute>} />
            <Route path="/instructor" element={<ProtectedRoute role="instructor"><InstructorDashboard /></ProtectedRoute>} />
            <Route path="/ta" element={<ProtectedRoute role="ta"><TADashboard /></ProtectedRoute>} />
            <Route path="/student" element={<ProtectedRoute role="student"><StudentDashboard /></ProtectedRoute>} />
          </Routes>
        </Router>
      </ToastProvider>
    </ThemeProvider>
  );
}

export default App;
