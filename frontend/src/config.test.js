const loadConfig = (env) => {
  const saved = { ...process.env };
  Object.keys(process.env).filter((k) => k.startsWith('REACT_APP_')).forEach((k) => delete process.env[k]);
  Object.assign(process.env, env);
  let config;
  jest.isolateModules(() => { config = require('./config'); });
  process.env = saved;
  return config;
};

test('defaults to the local backend when nothing is set', () => {
  expect(loadConfig({}).API_BASE).toBe('http://localhost:8000');
  expect(loadConfig({}).DEMO).toBe(false);
});

test('an explicit URL is used as given', () => {
  expect(loadConfig({ REACT_APP_API_URL: 'https://api.example.test' }).API_BASE).toBe('https://api.example.test');
});

test('an empty URL means the same host as the page (backend serves the website)', () => {
  expect(loadConfig({ REACT_APP_API_URL: '' }).API_BASE).toBe('');
});

test('demo mode is switched on only by REACT_APP_DEMO=true', () => {
  expect(loadConfig({ REACT_APP_DEMO: 'true' }).DEMO).toBe(true);
  expect(loadConfig({ REACT_APP_DEMO: 'false' }).DEMO).toBe(false);
});
