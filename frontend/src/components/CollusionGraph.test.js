import React from 'react';
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import CollusionGraph from './CollusionGraph';
import { ToastProvider } from './Toast';

jest.mock('axios');

const GRAPH = {
  assignment_id: 5,
  total_submissions: 3,
  communities: [{
    community_size: 2, members: [1, 2], source_submission_id: 1, source_submitted_at: '2026-04-18T09:00:00',
    copy_chain: [{ from: 1, to: 2, similarity: 0.95 }], average_similarity: 0.95, risk_level: 'HIGH',
  }],
  graph: {
    nodes: [
      { id: 1, student_name: 'Asha Rao', submitted_at: '2026-04-18T09:00:00', similarity_score: 0.95, community_id: 0 },
      { id: 2, student_name: 'Ben Roy', submitted_at: '2026-04-18T11:00:00', similarity_score: 0.95, community_id: 0 },
      { id: 3, student_name: 'Chen Li', submitted_at: '2026-04-18T12:00:00', similarity_score: 0, community_id: 1 },
    ],
    edges: [{ source: 1, target: 2, weight: 0.95, severity: 'HIGH', color: '#dc2626' }],
  },
};

const EXPLANATION = {
  final_score: 0.95, verdict: 'High - Plagiarism Likely', dominant_signal: 'EXACT_COPY',
  explanation_text: 'Flagged primarily due to exact text matches across 100% of content (after normalisation).',
  feature_contributions: {
    semantic_similarity: { value: 0.9, shap: 0.05, impact: 'increases', applicable: true },
    fingerprint_match: { value: 1.0, shap: 0.4, impact: 'increases', applicable: true },
    ast_structural_match: { value: 0, shap: 0, impact: 'neutral', applicable: false },
  },
};

const renderGraph = (assignmentId = 5) => render(<ToastProvider><CollusionGraph assignmentId={assignmentId} /></ToastProvider>);

const SUBMISSION = {
  submission_id: 1, assignment_id: 5, student_name: 'Asha Rao', roll_number: '2026CS001', submitted_at: '2026-04-18T09:00:00',
  is_late: false, file_name: '5_1.txt', file_type: '.txt', content_error: null,
  content: 'Federated Learning for Hospitals\n\nAbstract\nThis paper studies privacy.',
  matches: [{ submission_id: 2, student_name: 'Ben Roy', similarity: 0.95 }],
};

beforeEach(() => {
  axios.get.mockImplementation((url) => {
    if (url.includes('/api/graph/submission/')) {
      const id = Number(url.split('/').pop());
      return Promise.resolve({ data: id === 2 ? { ...SUBMISSION, submission_id: 2, student_name: 'Ben Roy', content: 'Second paper text' } : SUBMISSION });
    }
    return Promise.resolve({ data: GRAPH });
  });
  axios.post.mockResolvedValue({ data: EXPLANATION });
});

test('asks for an assignment before loading anything', () => {
  renderGraph(null);
  expect(screen.getByText(/select an assignment/i)).toBeInTheDocument();
  expect(axios.get).not.toHaveBeenCalled();
});

test('loads the graph and lists the suspected group with its probable original', async () => {
  renderGraph();
  expect(await screen.findByText('Suspected groups')).toBeInTheDocument();
  expect(axios.get).toHaveBeenCalledWith(expect.stringContaining('/api/graph/assignment/5/collusion'), expect.anything());
  expect(screen.getByText('HIGH')).toBeInTheDocument();
  expect(screen.getByText(/2 students/)).toBeInTheDocument();
  expect(screen.getByText(/Probable original/).textContent).toContain('Asha Rao');
  expect(screen.getByText(/Likely copy chain/).textContent).toContain('Asha Rao → Ben Roy (95%)');
  expect(screen.getByRole('img', { name: /similarity network/i })).toBeInTheDocument();
});

test('clicking a link and asking for an explanation shows the signals', async () => {
  const { container } = renderGraph();
  await screen.findByText('Suspected groups');

  fireEvent.click(container.querySelector('line.graph-edge-hit'));
  fireEvent.click(screen.getByRole('button', { name: /explain this flag/i }));

  expect(await screen.findByText(/Exact copy/)).toBeInTheDocument();
  expect(axios.post).toHaveBeenCalledWith(expect.stringContaining('/api/explain/compare'), { submission_id_a: 1, submission_id_b: 2 });
  expect(screen.getByText(/Exact text match \(100%\)/)).toBeInTheDocument();
  expect(screen.queryByText(/Code structure/)).not.toBeInTheDocument();
  expect(screen.getByText(/not proof of intent/i)).toBeInTheDocument();
});

const clickNode = (container, index = 0) => fireEvent.click(container.querySelectorAll('g.graph-node')[index]);
const viewportTransform = (container) => container.querySelector('[data-testid="graph-viewport"]').getAttribute('transform');

test('clicking a student shows their details, closest matches and a See submission button', async () => {
  const { container } = renderGraph();
  await screen.findByText('Suspected groups');

  clickNode(container, 0);

  expect(screen.getByRole('button', { name: /see submission/i })).toBeInTheDocument();
  expect(screen.getByText(/Closest matches at this cut-off/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: /Ben Roy · 95%/ })).toBeInTheDocument();
});

test('See submission opens the full paper, and a match can be opened from inside it', async () => {
  const { container } = renderGraph();
  await screen.findByText('Suspected groups');
  clickNode(container, 0);

  fireEvent.click(screen.getByRole('button', { name: /see submission/i }));

  const dialog = await screen.findByRole('dialog');
  expect(axios.get).toHaveBeenCalledWith(expect.stringContaining('/api/graph/submission/1'));
  expect(await screen.findByText(/This paper studies privacy/)).toBeInTheDocument();
  expect(dialog).toHaveTextContent('2026CS001');
  expect(dialog).toHaveTextContent('5_1.txt');

  fireEvent.click(within(dialog).getByRole('button', { name: /Ben Roy · 95%/ }));
  expect(await screen.findByText('Second paper text')).toBeInTheDocument();

  fireEvent.click(screen.getByRole('button', { name: /close/i }));
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
});

test('a submission that cannot be loaded shows the reason instead of failing silently', async () => {
  const { container } = renderGraph();
  await screen.findByText('Suspected groups');
  axios.get.mockImplementation((url) => (url.includes('/api/graph/submission/')
    ? Promise.reject({ response: { data: { detail: 'You do not have access to this course.' } } })
    : Promise.resolve({ data: GRAPH })));
  clickNode(container, 2);
  fireEvent.click(screen.getByRole('button', { name: /see submission/i }));
  expect(await screen.findByText('You do not have access to this course.')).toBeInTheDocument();
});

test('a file that is gone is explained inside the viewer', async () => {
  const { container } = renderGraph();
  await screen.findByText('Suspected groups');
  axios.get.mockImplementation((url) => (url.includes('/api/graph/submission/')
    ? Promise.resolve({ data: { ...SUBMISSION, content: null, content_error: 'The file is no longer available on the server.' } })
    : Promise.resolve({ data: GRAPH })));
  clickNode(container, 0);
  fireEvent.click(screen.getByRole('button', { name: /see submission/i }));
  expect(await screen.findByText(/no longer available/)).toBeInTheDocument();
});

test('shows an empty state when the assignment has no submissions', async () => {
  axios.get.mockResolvedValue({ data: { ...GRAPH, communities: [], graph: { nodes: [], edges: [] } } });
  renderGraph();
  await waitFor(() => expect(screen.getByText(/no submissions yet/i)).toBeInTheDocument());
});

test('reloads when the similarity cut-off changes', async () => {
  renderGraph();
  await screen.findByText('Suspected groups');
  fireEvent.change(screen.getByRole('slider'), { target: { value: '0.8' } });
  await waitFor(() => expect(axios.get).toHaveBeenLastCalledWith(expect.anything(), { params: { threshold: 0.8 } }));
});

describe('interactive graph', () => {
  test('draws one element per student and per link', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');
    expect(container.querySelectorAll('g.graph-node')).toHaveLength(3);
    expect(container.querySelectorAll('line.graph-edge')).toHaveLength(1);
    expect(screen.getByRole('button', { name: /zoom in/i })).toBeInTheDocument();
    expect(screen.getByText(/Scroll to zoom/)).toBeInTheDocument();
  });

  test('the zoom buttons change the view and Fit restores a framed view', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');
    const scaleOf = () => Number(/scale\(([\d.]+)\)/.exec(viewportTransform(container))[1]);
    const framed = scaleOf();

    fireEvent.click(screen.getByRole('button', { name: /zoom in/i }));
    await waitFor(() => expect(scaleOf()).toBeGreaterThan(framed * 1.4));
    fireEvent.click(screen.getByRole('button', { name: /zoom out/i }));
    await waitFor(() => expect(scaleOf()).toBeLessThan(framed * 1.2));
    fireEvent.click(screen.getByRole('button', { name: /fit graph/i }));
    await waitFor(() => expect(scaleOf()).toBeCloseTo(framed, 1));
  });

  test('scrolling over the graph zooms it', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');
    const before = viewportTransform(container);
    fireEvent.wheel(container.querySelector('svg'), { deltaY: -300, clientX: 100, clientY: 100 });
    await waitFor(() => expect(viewportTransform(container)).not.toBe(before));
  });

  test('hovering a student dims the others and leaving restores them', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');
    const nodes = container.querySelectorAll('g.graph-node');
    const loner = nodes[2]; // Chen Li has no links
    expect(loner.style.opacity).toBe('0.5');

    fireEvent.mouseEnter(nodes[0]);
    expect(nodes[1].style.opacity).toBe('1'); // linked neighbour stays lit
    expect(loner.style.opacity).toBe('0.12'); // unrelated student fades
    fireEvent.mouseLeave(nodes[0]);
    expect(loner.style.opacity).toBe('0.5');
  });

  test('clicking the empty background clears the selection', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');
    clickNode(container, 0);
    expect(screen.getByRole('button', { name: /see submission/i })).toBeInTheDocument();

    fireEvent.click(container.querySelector('svg'));
    expect(screen.queryByRole('button', { name: /see submission/i })).not.toBeInTheDocument();
  });

  test('the layout is kept when the similarity cut-off changes', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');
    const position = () => {
      const [x, y] = /translate\(([-\d.e]+),([-\d.e]+)\)/.exec(container.querySelector('g.graph-node').getAttribute('transform')).slice(1).map(Number);
      return { x, y };
    };
    const before = position();

    await act(async () => { fireEvent.change(screen.getByRole('slider'), { target: { value: '0.8' } }); });
    await waitFor(() => expect(axios.get).toHaveBeenLastCalledWith(expect.anything(), { params: { threshold: 0.8 } }));
    await screen.findByText('Suspected groups');

    const after = position();
    expect(Math.hypot(after.x - before.x, after.y - before.y)).toBeLessThan(60); // morphs, does not restart from scratch
  });

  test('the current graph stays on screen while a new cut-off loads', async () => {
    const { container } = renderGraph();
    await screen.findByText('Suspected groups');

    let finish;
    axios.get.mockImplementationOnce(() => new Promise((resolve) => { finish = () => resolve({ data: GRAPH }); }));
    fireEvent.change(screen.getByRole('slider'), { target: { value: '0.7' } });

    expect(await screen.findByText('Updating…')).toBeInTheDocument();
    expect(container.querySelectorAll('g.graph-node')).toHaveLength(3); // not replaced by "Loading graph…"
    expect(screen.queryByText('Loading graph…')).not.toBeInTheDocument();

    await act(async () => { finish(); });
    await waitFor(() => expect(screen.queryByText('Updating…')).not.toBeInTheDocument());
    expect(container.querySelectorAll('g.graph-node')).toHaveLength(3);
  });
});
