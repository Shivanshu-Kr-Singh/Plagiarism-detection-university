import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import axios from 'axios';
import { ToastProvider } from '../components/Toast';
import { ThemeProvider } from '../context/ThemeContext';
import Login from './Login';

jest.mock('axios');

let mockDemo = false;
jest.mock('../config', () => ({
  API_BASE: '',
  get DEMO() { return mockDemo; },
  DEMO_ACCOUNT: { username: 'prof_meera', password: 'demo-pass-123', name: 'Dr. Meera Iyer' },
}));

const renderLogin = (demo) => {
  mockDemo = demo;
  return render(
    <ThemeProvider><ToastProvider>
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/instructor" element={<p>instructor home</p>} />
          <Route path="/student" element={<p>student home</p>} />
        </Routes>
      </MemoryRouter>
    </ToastProvider></ThemeProvider>,
  );
};

beforeEach(() => {
  localStorage.clear();
  axios.post.mockResolvedValue({ status: 200, data: { user_id: 3, role: 'Instructor', access_token: 'tok' } });
});

test('the normal build has no demo card', () => {
  renderLogin(false);
  expect(screen.queryByText(/live demo/i)).not.toBeInTheDocument();
});

test('the demo build signs in as the instructor with one click and stores the session', async () => {
  renderLogin(true);
  expect(screen.getByText(/Live demo, read only/)).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: /explore as instructor/i }));

  expect(await screen.findByText('instructor home')).toBeInTheDocument();
  expect(axios.post).toHaveBeenCalledWith('/api/login', { username: 'prof_meera', password: 'demo-pass-123' });
  expect(localStorage.getItem('access_token')).toBe('tok');
  expect(localStorage.getItem('username')).toBe('prof_meera');
});

test('the regular form still works in the demo build', async () => {
  renderLogin(true);
  fireEvent.change(document.querySelector('input[type="text"]'), { target: { value: 'someone' } });
  fireEvent.change(document.querySelector('input[type="password"]'), { target: { value: 'secret' } });
  fireEvent.submit(document.querySelector('form'));
  await waitFor(() => expect(axios.post).toHaveBeenCalledWith('/api/login', { username: 'someone', password: 'secret' }));
});

test('a failed login shows an error and stays on the page', async () => {
  axios.post.mockRejectedValue({ response: { status: 401 } });
  renderLogin(true);
  fireEvent.click(screen.getByRole('button', { name: /explore as instructor/i }));
  expect(await screen.findByText(/Invalid credentials/)).toBeInTheDocument();
  expect(screen.queryByText('instructor home')).not.toBeInTheDocument();
});
