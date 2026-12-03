import React, { useEffect, useMemo, useState } from 'react';
import axios from 'axios';
import { API_BASE } from '../config';
import ForceGraph from './ForceGraph';
import { useToast } from './Toast';

const PALETTE = ['#2563eb', '#db2777', '#059669', '#d97706', '#7c3aed', '#0891b2', '#dc2626', '#65a30d'];
const FEATURE_LABELS = {
  fingerprint_match: 'Exact text match',
  ast_structural_match: 'Code structure',
  semantic_similarity: 'Meaning (semantic)',
};
const SIGNAL_LABELS = {
  EXACT_COPY: 'Exact copy',
  STRUCTURAL_COPY: 'Structural copy',
  PARAPHRASE: 'Paraphrase',
  MIXED: 'Mixed signals',
  ORIGINAL: 'Looks original',
};
const RISK_STYLES = {
  HIGH: 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-300',
  MEDIUM: 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300',
  LOW: 'bg-gray-100 text-gray-600 dark:bg-gray-700 dark:text-gray-300',
};

const formatTime = (iso) => (iso ? new Date(iso).toLocaleString() : 'unknown time');

/**
 * Collusion network for one assignment.
 * Nodes are submissions (colour = Louvain community), edges are similarities (red = high, amber = medium).
 * Click an edge to compare that pair and ask the backend to explain its score.
 */
const CollusionGraph = ({ assignmentId }) => {
  const { showToast } = useToast();
  const [threshold, setThreshold] = useState(0.4);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedEdge, setSelectedEdge] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [explaining, setExplaining] = useState(false);
  const [viewer, setViewer] = useState(null); // {loading, error, data}

  // A different assignment is a different graph: drop everything. A new cut-off keeps the current
  // graph on screen (and the selected student) while the new links load, so it morphs instead of blinking out.
  useEffect(() => {
    setData(null);
    setSelectedNode(null);
  }, [assignmentId]);

  useEffect(() => {
    if (!assignmentId) return undefined;
    let cancelled = false;
    setLoading(true);
    setSelectedEdge(null);
    setExplanation(null);
    axios
      .get(`${API_BASE}/api/graph/assignment/${assignmentId}/collusion`, { params: { threshold } })
      .then((res) => { if (!cancelled) setData(res.data); })
      .catch((err) => {
        if (!cancelled) {
          setData(null);
          showToast(err.response?.data?.detail || 'Failed to load the collusion graph.', 'error');
        }
      })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [assignmentId, threshold]); // eslint-disable-line react-hooks/exhaustive-deps

  const nodes = data?.graph?.nodes;
  const edges = data?.graph?.edges;
  const nodeById = useMemo(() => Object.fromEntries((nodes || []).map((n) => [n.id, n])), [nodes]);
  const sourceIds = useMemo(() => new Set((data?.communities || []).map((c) => c.source_submission_id)), [data]);

  const explain = async (edge) => {
    setExplaining(true);
    setExplanation(null);
    try {
      const res = await axios.post(`${API_BASE}/api/explain/compare`, {
        submission_id_a: edge.source,
        submission_id_b: edge.target,
      });
      setExplanation(res.data);
    } catch (err) {
      showToast(err.response?.data?.detail || 'Could not explain this pair.', 'error');
    } finally {
      setExplaining(false);
    }
  };

  const openSubmission = async (submissionId) => {
    setViewer({ loading: true, error: null, data: null });
    try {
      const res = await axios.get(`${API_BASE}/api/graph/submission/${submissionId}`);
      setViewer({ loading: false, error: null, data: res.data });
    } catch (err) {
      setViewer({ loading: false, error: err.response?.data?.detail || 'Could not load this submission.', data: null });
    }
  };

  const chooseEdge = (edge) => {
    setSelectedEdge(edge);
    setSelectedNode(null);
    setExplanation(null);
  };

  const name = (id) => nodeById[id]?.student_name || `#${id}`;
  const radiusOf = (node) => (nodes.length > 30 ? 6 : 9) + (nodes.length > 30 ? 7 : 9) * (node.similarity_score || 0);
  const firstName = (node) => (node.student_name || `#${node.id}`).split(' ')[0];
  const color = (node) => (node.community_id == null ? '#9ca3af' : PALETTE[node.community_id % PALETTE.length]);
  const strongestLinks = (id) =>
    edges
      .filter((e) => e.source === id || e.target === id)
      .map((e) => ({ id: e.source === id ? e.target : e.source, name: name(e.source === id ? e.target : e.source), weight: e.weight }))
      .sort((a, b) => b.weight - a.weight)
      .slice(0, 6);

  return (
    <div className="bg-white dark:bg-gray-800 rounded-2xl border border-gray-200 dark:border-gray-700 shadow-sm overflow-hidden">
      <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 bg-gray-50 dark:bg-gray-700/50 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-bold text-gray-900 dark:text-white">Collusion Graph</h2>
          <p className="text-xs text-gray-500 dark:text-gray-400 mt-0.5">
            Each dot is a submission and each line a similarity above the cut-off. Colours are groups of students whose
            work is mutually similar. A ring marks the probable original (earliest submission) of a group.
          </p>
        </div>
        <label className="flex items-center gap-2 text-xs font-semibold text-gray-600 dark:text-gray-400">
          Minimum similarity
          <input
            type="range" min="0.2" max="0.95" step="0.05" value={threshold}
            onChange={(e) => setThreshold(parseFloat(e.target.value))}
            className="w-32"
          />
          <span className="w-10 text-gray-900 dark:text-white">{Math.round(threshold * 100)}%</span>
          <span className="w-16 font-normal text-gray-400" aria-live="polite">{loading && data ? 'Updating…' : ''}</span>
        </label>
      </div>

      {!assignmentId ? (
        <p className="p-8 text-center text-sm text-gray-400">Select an assignment to see its graph.</p>
      ) : loading && !data ? (
        <p className="p-8 text-center text-sm text-gray-400">Loading graph…</p>
      ) : !data ? (
        <p className="p-8 text-center text-sm text-gray-400">No graph available.</p>
      ) : data.graph.nodes.length === 0 ? (
        <p className="p-8 text-center text-sm text-gray-400">This assignment has no submissions yet.</p>
      ) : (
        <div className="p-4 sm:p-6 space-y-6">
          <div>
            <ForceGraph
              nodes={nodes}
              edges={edges}
              colorOf={color}
              radiusOf={radiusOf}
              labelOf={firstName}
              sourceIds={sourceIds}
              selectedNodeId={selectedNode}
              selectedEdgeKey={selectedEdge ? `${selectedEdge.source}-${selectedEdge.target}` : null}
              onNodeClick={(n) => { setSelectedNode(n.id); setSelectedEdge(null); setExplanation(null); }}
              onEdgeClick={chooseEdge}
              onBackgroundClick={() => { setSelectedNode(null); setSelectedEdge(null); setExplanation(null); }}
            />
            <div className="flex flex-wrap justify-center gap-4 mt-3 text-xs text-gray-500 dark:text-gray-400">
              <span className="flex items-center gap-1"><span className="inline-block w-5 h-1 rounded" style={{ background: '#dc2626' }} /> 60% or more</span>
              <span className="flex items-center gap-1"><span className="inline-block w-5 h-1 rounded" style={{ background: '#f59e0b' }} /> below 60%</span>
              <span>Colour = group · dashed ring = probable original · larger dot = higher best match</span>
              <span>{nodes.length} students · {edges.length} links at {Math.round(threshold * 100)}%+</span>
            </div>
          </div>

          {selectedNode != null && nodeById[selectedNode] && (
            <div className="rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-sm text-gray-700 dark:text-gray-200 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-semibold text-gray-900 dark:text-white">{nodeById[selectedNode].student_name}</p>
                  <p>Submission #{selectedNode} · submitted {formatTime(nodeById[selectedNode].submitted_at)}</p>
                  <p>Highest match with another submission: {Math.round((nodeById[selectedNode].similarity_score || 0) * 100)}%</p>
                </div>
                <button onClick={() => openSubmission(selectedNode)}
                  className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold transition">
                  See submission
                </button>
              </div>
              {strongestLinks(selectedNode).length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-1">Closest matches at this cut-off</p>
                  <ul className="flex flex-wrap gap-2">
                    {strongestLinks(selectedNode).map((l) => (
                      <li key={l.id}>
                        <button onClick={() => { setSelectedNode(l.id); }}
                          className="px-2 py-1 rounded-full bg-gray-100 dark:bg-gray-700 text-xs hover:bg-gray-200 dark:hover:bg-gray-600">
                          {l.name} · {Math.round(l.weight * 100)}%
                        </button>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {selectedEdge && (
            <div className="rounded-xl border border-gray-200 dark:border-gray-700 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-sm text-gray-900 dark:text-white">
                  <span className="font-semibold">{name(selectedEdge.source)}</span> ↔ <span className="font-semibold">{name(selectedEdge.target)}</span>
                  <span className="ml-2 text-gray-500 dark:text-gray-400">stored similarity {Math.round(selectedEdge.weight * 100)}%</span>
                </p>
                <button onClick={() => explain(selectedEdge)} disabled={explaining}
                  className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition disabled:opacity-50">
                  {explaining ? 'Explaining…' : 'Explain this flag'}
                </button>
              </div>
              {explanation && (
                <div className="space-y-3 text-sm">
                  <p className="text-gray-800 dark:text-gray-100">
                    <span className="font-semibold">{SIGNAL_LABELS[explanation.dominant_signal] || explanation.dominant_signal}</span>
                    {' · '}{Math.round(explanation.final_score * 100)}% · {explanation.verdict}
                  </p>
                  <p className="text-gray-600 dark:text-gray-300">{explanation.explanation_text}</p>
                  <div className="space-y-2">
                    {Object.entries(explanation.feature_contributions)
                      .filter(([, c]) => c.applicable)
                      .map(([key, c]) => (
                        <div key={key}>
                          <div className="flex justify-between text-xs text-gray-500 dark:text-gray-400">
                            <span>{FEATURE_LABELS[key] || key} ({Math.round(c.value * 100)}%)</span>
                            <span>{c.shap >= 0 ? '+' : ''}{(c.shap * 100).toFixed(1)} points vs. an unrelated pair</span>
                          </div>
                          <div className="h-2 rounded bg-gray-100 dark:bg-gray-700 overflow-hidden">
                            <div className={`h-full ${c.shap >= 0 ? 'bg-red-500' : 'bg-green-500'}`}
                              style={{ width: `${Math.min(100, Math.abs(c.shap) * 200)}%` }} />
                          </div>
                        </div>
                      ))}
                  </div>
                  <p className="text-xs text-gray-400">
                    This explains how the score was computed. It is evidence for a human decision, not proof of intent.
                  </p>
                </div>
              )}
            </div>
          )}

          <div>
            <h3 className="text-sm font-bold text-gray-900 dark:text-white mb-2">Suspected groups</h3>
            {data.communities.length === 0 ? (
              <p className="text-sm text-gray-400">No groups at this similarity level.</p>
            ) : (
              <ul className="space-y-3">
                {data.communities.map((c) => (
                  <li key={c.members.join('-')} className="rounded-xl border border-gray-200 dark:border-gray-700 p-4 text-sm">
                    <div className="flex flex-wrap items-center gap-2 mb-1">
                      <span className="font-semibold text-gray-900 dark:text-white">{c.community_size} students</span>
                      <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${RISK_STYLES[c.risk_level]}`}>{c.risk_level}</span>
                      <span className="text-xs text-gray-500 dark:text-gray-400">average similarity {Math.round(c.average_similarity * 100)}%</span>
                    </div>
                    <p className="text-gray-700 dark:text-gray-200">
                      Probable original: <span className="font-semibold">{name(c.source_submission_id)}</span>
                      {' '}({formatTime(c.source_submitted_at)}). Earliest submission is a hint, not proof.
                    </p>
                    <p className="text-gray-600 dark:text-gray-300 mt-1">
                      Likely copy chain: {c.copy_chain.map((l) => `${name(l.from)} → ${name(l.to)} (${Math.round(l.similarity * 100)}%)`).join(', ')}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
      {viewer && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50" role="dialog" aria-modal="true" aria-label="Submission">
          <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-xl w-full max-w-3xl max-h-[90vh] flex flex-col">
            <div className="flex items-start justify-between gap-4 px-6 py-4 border-b border-gray-200 dark:border-gray-700">
              <div className="min-w-0">
                {viewer.data ? (
                  <>
                    <h3 className="font-bold text-gray-900 dark:text-white">{viewer.data.student_name}</h3>
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      {viewer.data.roll_number} · {viewer.data.file_name} · submitted {formatTime(viewer.data.submitted_at)}
                      {viewer.data.is_late ? ' · late' : ''}
                    </p>
                  </>
                ) : (
                  <h3 className="font-bold text-gray-900 dark:text-white">Submission</h3>
                )}
              </div>
              <button onClick={() => setViewer(null)} aria-label="Close"
                className="px-3 py-1 rounded-lg text-sm font-semibold text-gray-600 dark:text-gray-300 hover:bg-gray-100 dark:hover:bg-gray-700">
                Close
              </button>
            </div>
            <div className="p-6 overflow-y-auto space-y-4">
              {viewer.loading && <p className="text-sm text-gray-400">Loading submission…</p>}
              {viewer.error && <p className="text-sm text-red-600">{viewer.error}</p>}
              {viewer.data && (
                <>
                  {viewer.data.matches.length > 0 && (
                    <div>
                      <p className="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-1">Most similar submissions</p>
                      <ul className="flex flex-wrap gap-2">
                        {viewer.data.matches.slice(0, 5).map((m) => (
                          <li key={m.submission_id}>
                            <button onClick={() => openSubmission(m.submission_id)}
                              className="px-2 py-1 rounded-full bg-gray-100 dark:bg-gray-700 text-xs text-gray-700 dark:text-gray-200 hover:bg-gray-200 dark:hover:bg-gray-600">
                              {m.student_name} · {Math.round(m.similarity * 100)}%
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {viewer.data.content != null ? (
                    <pre className="whitespace-pre-wrap break-words text-sm leading-relaxed text-gray-800 dark:text-gray-100 font-serif">
                      {viewer.data.content}
                    </pre>
                  ) : (
                    <p className="text-sm text-gray-500 dark:text-gray-400">{viewer.data.content_error || 'No content available.'}</p>
                  )}
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default CollusionGraph;
