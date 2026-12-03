import axios from 'axios';
import { answerStaticRequest, installStaticDemo } from './staticDemo';

const FILES = {
  'meta.json': {
    login: { username: 'prof_meera', password: 'demo-pass-123', user_id: 3 },
    courses: { courses: [{ id: 7, name: 'Research Methods' }] },
    assignments: { assignments: [{ id: 21, title: 'Research Paper' }] },
    submissions: { submissions: [{ submission_id: 5 }] },
    reports: { reports: [] },
  },
  'graph-0.40.json': { graph: { nodes: [1, 2], edges: [{ source: 1, target: 2, weight: 0.5 }] }, communities: [], tag: '40' },
  'graph-0.50.json': { graph: { nodes: [], edges: [] }, communities: [], tag: '50' },
  'graph-0.20.json': { graph: { nodes: [], edges: [] }, communities: [], tag: '20' },
  'graph-0.95.json': { graph: { nodes: [], edges: [] }, communities: [], tag: '95' },
  'explain.json': { '5-9': { final_score: 0.7, dominant_signal: 'PARAPHRASE' } },
  'submissions/5.json': { submission_id: 5, file_name: '21_5.txt', content: 'Abstract text', matches: [] },
};
const load = async (name) => {
  if (!(name in FILES)) throw new Error(`no file ${name}`);
  return FILES[name];
};
const ask = (method, url, extra = {}) => answerStaticRequest({ method, url, ...extra }, load);

describe('answerStaticRequest', () => {
  test('signs in only with the demo account', async () => {
    const good = await ask('post', 'http://x/api/login', { data: JSON.stringify({ username: 'prof_meera', password: 'demo-pass-123' }) });
    expect(good.status).toBe(200);
    expect(good.data).toMatchObject({ role: 'Instructor', user_id: 3, access_token: 'static-demo' });
    const bad = await ask('post', '/api/login', { data: JSON.stringify({ username: 'prof_meera', password: 'nope' }) });
    expect(bad.status).toBe(401);
  });

  test('serves the instructor pages from the recording', async () => {
    expect((await ask('get', '/api/instructor/courses')).data.courses[0].id).toBe(7);
    expect((await ask('get', '/api/instructor/assignments/7')).data.assignments[0].id).toBe(21);
    expect((await ask('get', '/api/instructor/submissions/21')).data.submissions).toHaveLength(1);
    expect((await ask('get', '/api/instructor/tas')).data).toEqual({ tas: [] });
  });

  test('picks the recorded graph nearest to the slider position', async () => {
    expect((await ask('get', '/api/graph/assignment/21/collusion', { params: { threshold: 0.4 } })).data.tag).toBe('40');
    expect((await ask('get', '/api/graph/assignment/21/collusion', { params: { threshold: 0.48 } })).data.tag).toBe('50');
    expect((await ask('get', '/api/graph/assignment/21/collusion', { params: { threshold: 0.99 } })).data.tag).toBe('95');
    expect((await ask('get', '/api/graph/assignment/21/collusion', { params: { threshold: 0.01 } })).data.tag).toBe('20');
    expect((await ask('get', '/api/graph/assignment/21/collusion')).data.tag).toBe('40'); // default cut-off
  });

  test('returns a student paper, and the same paper as a file', async () => {
    expect((await ask('get', '/api/graph/submission/5')).data.content).toBe('Abstract text');
    const file = await ask('get', '/api/ta/submission-file/5');
    expect(file.data).toBeInstanceOf(Blob);
    expect(file.headers['content-type']).toMatch(/^text\/plain/);
    expect(file.headers['content-disposition']).toContain('21_5.txt');
  });

  test('explains a recorded pair regardless of the order it is asked in', async () => {
    const a = await ask('post', '/api/explain/compare', { data: JSON.stringify({ submission_id_a: 5, submission_id_b: 9 }) });
    const b = await ask('post', '/api/explain/compare', { data: JSON.stringify({ submission_id_a: 9, submission_id_b: 5 }) });
    expect(a.data.dominant_signal).toBe('PARAPHRASE');
    expect(b.data).toEqual(a.data);
    const unknown = await ask('post', '/api/explain/compare', { data: JSON.stringify({ submission_id_a: 1, submission_id_b: 2 }) });
    expect(unknown.status).toBe(404);
  });

  test('refuses every write', async () => {
    for (const [method, url] of [['post', '/api/admin/create-user'], ['put', '/api/instructor/modify-assignment/21'], ['delete', '/api/x'], ['post', '/api/student/submit']]) {
      const res = await ask(method, url);
      expect(res.status).toBe(403);
      expect(res.data.detail).toMatch(/read-only demo/);
    }
  });

  test('says so for anything that was not recorded', async () => {
    expect((await ask('get', '/api/admin/students')).status).toBe(404);
    expect((await ask('get', '/api/ta/report/1/2')).data.detail).toMatch(/not included/);
  });
});

describe('installStaticDemo with real axios', () => {
  const client = () => {
    const instance = axios.create();
    installStaticDemo(instance, load);
    return instance;
  };

  test('a normal axios call is answered without any network', async () => {
    const res = await client().get('http://localhost:8000/api/graph/assignment/21/collusion', { params: { threshold: 0.5 } });
    expect(res.status).toBe(200);
    expect(res.data.tag).toBe('50');
  });

  test('errors reach the caller the way a real server error would', async () => {
    await expect(client().post('/api/admin/create-user', {})).rejects.toMatchObject({
      response: { status: 403, data: { detail: expect.stringMatching(/read-only/) } },
    });
    await expect(client().post('/api/login', { username: 'x', password: 'y' })).rejects.toMatchObject({ response: { status: 401 } });
  });

  test('a file that is missing from the recording becomes a 404, not a crash', async () => {
    await expect(client().get('/api/graph/submission/999')).rejects.toMatchObject({ response: { status: 404 } });
  });

  test('file downloads come back as a Blob', async () => {
    const res = await client().get('/api/ta/submission-file/5', { responseType: 'blob' });
    expect(res.data).toBeInstanceOf(Blob);
  });
});
