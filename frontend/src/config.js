// Base URL of the backend API, set at build time with REACT_APP_API_URL.
// An empty value means "the same host as this page" (used when the backend serves the website).
export const API_BASE = process.env.REACT_APP_API_URL ?? 'http://localhost:8000';

// Public read-only demo build: adds a one-click sign-in and opens the collusion graph first.
export const DEMO = process.env.REACT_APP_DEMO === 'true';
export const DEMO_ACCOUNT = { username: 'prof_meera', password: 'demo-pass-123', name: 'Dr. Meera Iyer' };
