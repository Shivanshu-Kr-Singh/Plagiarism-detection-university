import axios, { AxiosError } from 'axios';

/**
 * Replays recorded answers of the real backend, so the demo can be hosted on a plain static file host.
 *
 * Every response comes from files exported by scripts/demo_data/export_static_demo.py: the collusion graph at each
 * slider position, each student's paper, and the explanation of every linked pair. The replay is read only: any
 * write is refused, exactly like the live read-only demo.
 */

const THRESHOLDS = Array.from({ length: 16 }, (_, i) => Math.round((0.2 + 0.05 * i) * 100) / 100);
const READ_ONLY = { detail: 'This is a read-only demo. Changes are disabled.' };
const NOT_IN_DEMO = { detail: 'This is not included in the static demo.' };

const nearestThreshold = (value) => {
  const wanted = Number.isFinite(Number(value)) ? Number(value) : 0.4;
  return THRESHOLDS.reduce((best, t) => (Math.abs(t - wanted) < Math.abs(best - wanted) ? t : best), THRESHOLDS[0]);
};

const pathOf = (url) => {
  try {
    return new URL(url, 'http://static.demo').pathname;
  } catch (_) {
    return url;
  }
};

/**
 * Answers one API request from recorded data.
 *
 * @param {{method: string, url: string, params?: object, data?: any}} request an axios-style request
 * @param {(name: string) => Promise<any>} load returns the parsed JSON file with this name, e.g. "meta.json"
 * @returns {Promise<{status: number, data: any, headers?: object}>}
 */
export async function answerStaticRequest(request, load) {
  const method = (request.method || 'get').toLowerCase();
  const path = pathOf(request.url);
  const body = typeof request.data === 'string' && request.data ? JSON.parse(request.data) : request.data || {};
  const ok = (data, headers = {}) => ({ status: 200, data, headers });
  const fail = (status, data) => ({ status, data, headers: {} });

  if (method === 'post' && path === '/api/login') {
    const { login } = await load('meta.json');
    if (body.username === login.username && body.password === login.password) {
      return ok({ message: 'Login successful', user_id: login.user_id, role: 'Instructor', access_token: 'static-demo' });
    }
    return fail(401, { detail: 'Invalid credentials' });
  }

  if (method === 'post' && path === '/api/explain/compare') {
    const a = Math.min(body.submission_id_a, body.submission_id_b);
    const b = Math.max(body.submission_id_a, body.submission_id_b);
    const explanation = (await load('explain.json'))[`${a}-${b}`];
    return explanation ? ok(explanation) : fail(404, { detail: 'This pair is not part of the recorded demo.' });
  }

  if (method !== 'get') return fail(403, READ_ONLY);

  const meta = await load('meta.json');
  let match;
  if (path === '/api/instructor/courses') return ok(meta.courses);
  if (/^\/api\/instructor\/assignments\/\d+$/.test(path)) return ok(meta.assignments);
  if (/^\/api\/instructor\/submissions\/\d+$/.test(path)) return ok(meta.submissions);
  if (/^\/api\/instructor\/similarity-reports\/\d+$/.test(path)) return ok(meta.reports);
  if (path === '/api/instructor/tas') return ok({ tas: [] });
  if (path === '/api/instructor/enrolled-students') return ok({ students: [] });
  if (path === '/api/instructor/ta-assignments') return ok({ tas: [] });
  if (/^\/api\/graph\/assignment\/\d+\/collusion$/.test(path)) {
    return ok(await load(`graph-${nearestThreshold(request.params?.threshold).toFixed(2)}.json`));
  }
  if ((match = /^\/api\/graph\/submission\/(\d+)$/.exec(path))) {
    return ok(await load(`submissions/${match[1]}.json`));
  }
  if ((match = /^\/api\/ta\/submission-file\/(\d+)$/.exec(path))) {
    const paper = await load(`submissions/${match[1]}.json`);
    return ok(new Blob([paper.content || ''], { type: 'text/plain' }), {
      'content-type': 'text/plain; charset=utf-8',
      'content-disposition': `inline; filename="${paper.file_name}"`,
    });
  }
  if (/^\/api\/ta\/report\//.test(path)) {
    return fail(404, { detail: 'Highlighted comparison reports are not included in the static demo.' });
  }
  return fail(404, NOT_IN_DEMO);
}

const cache = new Map();

/** Fetches (once) a recorded JSON file shipped with the site. */
export const loadRecorded = (name) => {
  if (!cache.has(name)) {
    const base = process.env.PUBLIC_URL || '.';
    cache.set(
      name,
      fetch(`${base}/demo-data/${name}`).then((res) => {
        if (!res.ok) throw new Error(`Missing recorded file ${name}`);
        return res.json();
      }),
    );
  }
  return cache.get(name);
};

/** Makes every axios request in the app answer from the recorded files instead of the network. */
export function installStaticDemo(instance = axios, load = loadRecorded) {
  instance.defaults.adapter = async (config) => {
    let answer;
    try {
      answer = await answerStaticRequest(config, load);
    } catch (err) {
      answer = { status: 404, data: { detail: 'This is not included in the static demo.' }, headers: {} };
    }
    const response = { data: answer.data, status: answer.status, statusText: String(answer.status), headers: answer.headers, config, request: {} };
    if (answer.status >= 200 && answer.status < 300) return response;
    throw new AxiosError(
      `Request failed with status code ${answer.status}`,
      answer.status >= 500 ? 'ERR_BAD_RESPONSE' : 'ERR_BAD_REQUEST',
      config,
      response.request,
      response,
    );
  };
}
