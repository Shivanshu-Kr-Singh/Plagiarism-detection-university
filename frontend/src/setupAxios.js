import axios from 'axios';
import { STATIC_DEMO } from './config';
import { installStaticDemo } from './staticDemo';

/**
 * Global axios configuration.
 *  - Attaches the JWT issued at login to every request.
 *  - On 401 (expired/invalid token) clears the session and returns to /login.
 *    Failed logins (401 from /api/login itself) are left to the login form.
 */
axios.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

axios.interceptors.response.use(
  (response) => response,
  (error) => {
    const url = error.config?.url || '';
    if (error.response?.status === 401 && !url.endsWith('/api/login') && !url.endsWith('/api/change-password')) {
      localStorage.removeItem('access_token');
      localStorage.removeItem('user_id');
      localStorage.removeItem('role');
      localStorage.removeItem('username');
      if (window.location.pathname !== '/login') {
        window.location.assign('/login');
      }
    }
    return Promise.reject(error);
  }
);

// The static demo has no server: answer every request from the recorded files.
if (STATIC_DEMO) installStaticDemo(axios);
