import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { API_BASE } from '../config';

// Words I never highlight — mirrors backend visualizer logic
const IGNORE_WORDS = new Set([
  'and','the','is','in','it','of','for','with','as','at','to','on','by','an',
  'a','be','this','that','was','are','or','so','if','not','but','from','have',
  'has','had','do','does','did','will','would','could','should','may','might',
  'return','def','class','import','print','self','true','false','none','null',
  'var','let','const','function','int','str','float','bool','void','public',
  'private','static','new','else','elif','while','for','try','except','pass',
]);

function getImportantTokens(text) {
  const tokens = text.toLowerCase().match(/\b\w+\b/g) || [];
  return new Set(tokens.filter(t => !IGNORE_WORDS.has(t) && t.length > 3));
}

function HighlightedCode({ content, matchTokens }) {
  const parts = useMemo(() => {
    if (!content) return [];
    // Split on word boundaries, preserving whitespace/punctuation
    return content.split(/(\b\w+\b)/g).map((part, i) => {
      const lower = part.toLowerCase().trim();
      if (lower && matchTokens.has(lower)) {
        return <mark key={i} className="bg-yellow-300 dark:bg-yellow-600/60 text-gray-900 dark:text-white rounded px-0.5">{part}</mark>;
      }
      return part;
    });
  }, [content, matchTokens]);

  return (
    <pre className="flex-1 text-xs font-mono bg-gray-950 p-4 rounded-xl overflow-auto border border-gray-700 leading-relaxed min-h-64 whitespace-pre-wrap text-gray-200">
      {parts}
    </pre>
  );
}

const ReportViewer = ({ isOpen, onClose, submission, role = 'ta' }) => {
  const [reportData, setReportData] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isOpen || !submission?.matchedWith) return;
    setReportData(null);
    setError(null);
    setIsLoading(true);

    const endpoint = role === 'instructor'
      ? `${API_BASE}/api/instructor/report/${submission.id}/${submission.matchedWith}`
      : `${API_BASE}/api/ta/report/${submission.id}/${submission.matchedWith}`;

    axios.get(endpoint)
      .then(res => setReportData(res.data))
      .catch(err => setError(err.response?.data?.detail || 'Failed to load report'))
      .finally(() => setIsLoading(false));
  }, [isOpen, submission, role]);

  // Compute shared tokens for highlighting
  const matchTokens = useMemo(() => {
    if (!reportData) return new Set();
    const t1 = getImportantTokens(reportData.new_submission?.content || '');
    const t2 = getImportantTokens(reportData.old_submission?.content || '');
    return new Set([...t1].filter(t => t2.has(t)));
  }, [reportData]);

  if (!isOpen || !submission) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm">
      <div className="bg-white dark:bg-gray-800 rounded-2xl shadow-2xl w-full max-w-6xl max-h-[92vh] flex flex-col border border-gray-200 dark:border-gray-700 overflow-hidden">

        {/* Header */}
        <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 flex items-center justify-between bg-gray-50 dark:bg-gray-700/50 flex-shrink-0">
          <div>
            <h3 className="text-lg font-bold text-gray-900 dark:text-white">
              Plagiarism Report — {submission.studentName}
            </h3>
            <div className="flex items-center gap-2 mt-1 flex-wrap">
              <span className="text-xs px-3 py-1 rounded-full font-bold bg-red-100 dark:bg-red-900/40 text-red-700 dark:text-red-300">
                🚩 Similarity: {submission.similarityScore}%
              </span>
              {reportData?.threshold != null && (
                <span className="text-xs px-2 py-1 rounded-full bg-blue-100 dark:bg-blue-900/40 text-blue-700 dark:text-blue-300 font-semibold">
                  Threshold: {reportData.threshold}%
                </span>
              )}
              {reportData?.compared_at && (
                <span className="text-xs text-gray-400 dark:text-gray-500">
                  Compared: {new Date(reportData.compared_at).toLocaleString()}
                </span>
              )}
              <span className="text-xs text-yellow-600 dark:text-yellow-400 font-medium">
                ● Highlighted = matching tokens
              </span>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-gray-400 hover:text-gray-600 dark:hover:text-gray-200 hover:bg-gray-100 dark:hover:bg-gray-700 transition"
          >
            <svg className="w-5 h-5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" d="M6 18L18 6M6 6l12 12" />
            </svg>
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-auto p-6">
          {isLoading ? (
            <div className="flex items-center justify-center h-64">
              <div className="flex flex-col items-center gap-3">
                <svg className="animate-spin w-8 h-8 text-indigo-500" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"/>
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"/>
                </svg>
                <p className="text-gray-500 dark:text-gray-400 text-sm">Loading file contents...</p>
              </div>
            </div>
          ) : error ? (
            <div className="flex items-center justify-center h-64">
              <div className="text-center">
                <div className="text-4xl mb-3">⚠️</div>
                <p className="text-red-600 dark:text-red-400 font-medium">{error}</p>
              </div>
            </div>
          ) : reportData ? (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {/* New submission */}
              <div className="flex flex-col gap-2">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-red-500 flex-shrink-0" />
                  <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                    Submission #{reportData.new_submission.id} — {submission.studentName}
                  </h4>
                </div>
                <HighlightedCode
                  content={reportData.new_submission.content}
                  matchTokens={matchTokens}
                />
                <p className="text-xs text-gray-400 dark:text-gray-500 truncate" title={reportData.new_submission.path}>
                  📁 {reportData.new_submission.path}
                </p>
              </div>

              {/* Matched submission */}
              <div className="flex flex-col gap-2">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-yellow-500 flex-shrink-0" />
                  <h4 className="text-sm font-semibold text-gray-700 dark:text-gray-300">
                    Matched Source #{reportData.old_submission.id}
                  </h4>
                </div>
                <HighlightedCode
                  content={reportData.old_submission.content}
                  matchTokens={matchTokens}
                />
                <p className="text-xs text-gray-400 dark:text-gray-500 truncate" title={reportData.old_submission.path}>
                  📁 {reportData.old_submission.path}
                </p>
              </div>
            </div>
          ) : null}
        </div>

        {/* Footer */}
        <div className="px-6 py-4 border-t border-gray-200 dark:border-gray-700 flex justify-between items-center bg-gray-50 dark:bg-gray-700/50 flex-shrink-0">
          <p className="text-xs text-gray-400 dark:text-gray-500">
            Report generated on-demand · Only shown for flagged submissions
          </p>
          <button
            onClick={onClose}
            className="px-6 py-2 rounded-xl bg-gray-800 dark:bg-gray-600 hover:bg-gray-900 dark:hover:bg-gray-500 text-white font-semibold text-sm transition"
          >
            Close Report
          </button>
        </div>
      </div>
    </div>
  );
};

export default ReportViewer;
