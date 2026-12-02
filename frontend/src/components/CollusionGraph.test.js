import React from 'react';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import CollusionGraph from './CollusionGraph';
import { ToastProvider } from './Toast';

// d3-force ships as ES modules, which Jest does not transform; a fixed layout is enough here.
jest.mock('d3-force', () => {
  const chain = () => {
    const sim = {};
    ['force', 'stop'].forEach((m) => { sim[m] = () => sim; });
    sim.tick = () => {};
    return sim;
  };
  const force = () => { const f = {}; ['id', 'distance', 'strength'].forEach((m) => { f[m] = () => f; }); return f; };
  return {
    forceSimulation: (nodes) => { nodes.forEach((n, i) => { n.x = 100 + i * 120; n.y = 200; }); return chain(); },
    forceLink: force, forceManyBody: force, forceCenter: force, forceCollide: force,
  };
});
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

beforeEach(() => {
  axios.get.mockResolvedValue({ data: GRAPH });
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

  fireEvent.click(container.querySelector('svg g.cursor-pointer'));
  fireEvent.click(screen.getByRole('button', { name: /explain this flag/i }));

  expect(await screen.findByText(/Exact copy/)).toBeInTheDocument();
  expect(axios.post).toHaveBeenCalledWith(expect.stringContaining('/api/explain/compare'), { submission_id_a: 1, submission_id_b: 2 });
  expect(screen.getByText(/Exact text match \(100%\)/)).toBeInTheDocument();
  expect(screen.queryByText(/Code structure/)).not.toBeInTheDocument();
  expect(screen.getByText(/not proof of intent/i)).toBeInTheDocument();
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
