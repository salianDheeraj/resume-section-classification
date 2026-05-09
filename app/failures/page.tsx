/**
 * Failure Analysis Page
 *
 * UI for viewing and analyzing parsing failures with visual debugging.
 *
 * Features:
 * - Failure classification and categorization
 * - Failure taxonomy with remediation suggestions
 * - Visual indication of failure locations on PDF
 * - Evidence and metrics for each failure
 * - Filtering by failure type
 */

'use client';

import { useEffect, useState } from 'react';

interface FailureRecord {
  kind: string;
  page_index: number;
  region_id: string | null;
  bbox: [number, number, number, number];
  evidence: Record<string, unknown>;
  remediation: string;
}

interface FailureAnalysisResponse {
  document_id: string;
  total_failures: number;
  failures: FailureRecord[];
}

const FAILURE_KIND_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  column_inversion: {
    bg: 'bg-orange-900',
    text: 'text-orange-200',
    border: 'border-orange-700',
  },
  orphan_heading: {
    bg: 'bg-purple-900',
    text: 'text-purple-200',
    border: 'border-purple-700',
  },
  overlap_corruption: {
    bg: 'bg-red-900',
    text: 'text-red-200',
    border: 'border-red-700',
  },
  fragmented_paragraph: {
    bg: 'bg-yellow-900',
    text: 'text-yellow-200',
    border: 'border-yellow-700',
  },
  sidebar_contamination: {
    bg: 'bg-pink-900',
    text: 'text-pink-200',
    border: 'border-pink-700',
  },
  unknown: {
    bg: 'bg-slate-700',
    text: 'text-slate-300',
    border: 'border-slate-600',
  },
};

export default function FailureAnalysisPage() {
  const [failures, setFailures] = useState<FailureRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedFailure, setSelectedFailure] = useState<FailureRecord | null>(null);
  const [documentId, setDocumentId] = useState('');
  const [kindFilter, setKindFilter] = useState<string>('');

  // Load failures
  useEffect(() => {
    if (documentId) {
      loadFailures();
    }
  }, [documentId]);

  async function loadFailures() {
    try {
      setLoading(true);
      setError(null);

      const response = await fetch(`/api/debug/failures/${documentId}`);
      if (!response.ok) {
        throw new Error(`Failed to load failures: ${response.statusText}`);
      }

      const data: FailureAnalysisResponse = await response.json();
      setFailures(data.failures || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
      setFailures([]);
    } finally {
      setLoading(false);
    }
  }

  const handleLoadFromUrl = () => {
    const params = new URLSearchParams(window.location.search);
    const docId = params.get('doc_id');
    if (docId) {
      setDocumentId(docId);
    }
  };

  useEffect(() => {
    handleLoadFromUrl();
  }, []);

  const filteredFailures = kindFilter
    ? failures.filter((f) => f.kind === kindFilter)
    : failures;

  const failuresByKind = failures.reduce(
    (acc, failure) => {
      acc[failure.kind] = (acc[failure.kind] || 0) + 1;
      return acc;
    },
    {} as Record<string, number>
  );

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-900 to-slate-800">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-white mb-2">Failure Analysis</h1>
          <p className="text-slate-300">
            Analyze and understand parsing failures with classification and remediation suggestions
          </p>
        </div>

        {/* Document Input */}
        <div className="mb-6 flex gap-2">
          <input
            type="text"
            placeholder="Enter document ID..."
            value={documentId}
            onChange={(e) => setDocumentId(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadFailures()}
            className="flex-1 px-4 py-2 bg-slate-700 border border-slate-600 rounded text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <button
            onClick={loadFailures}
            disabled={!documentId || loading}
            className="px-6 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-600 rounded text-white font-medium transition"
          >
            {loading ? 'Loading...' : 'Analyze'}
          </button>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-900 border border-red-700 rounded text-red-200">
            {error}
          </div>
        )}

        {documentId && !loading && (
          <>
            {/* Summary Stats */}
            <div className="grid grid-cols-1 md:grid-cols-7 gap-4 mb-6">
              <div className="bg-slate-700 border border-slate-600 rounded-lg p-4">
                <div className="text-2xl font-bold text-white">{failures.length}</div>
                <div className="text-sm text-slate-400">Total Failures</div>
              </div>

              {Object.entries(failuresByKind).map(([kind, count]) => {
                const colors = FAILURE_KIND_COLORS[kind] || FAILURE_KIND_COLORS.unknown;
                return (
                  <button
                    key={kind}
                    onClick={() => setKindFilter(kindFilter === kind ? '' : kind)}
                    className={`${colors.bg} border ${colors.border} rounded-lg p-4 transition hover:opacity-80 ${
                      kindFilter === kind ? 'ring-2 ring-blue-400' : ''
                    }`}
                  >
                    <div className={`text-2xl font-bold ${colors.text}`}>{count}</div>
                    <div className={`text-xs ${colors.text} opacity-75`}>
                      {kind.replace(/_/g, ' ')}
                    </div>
                  </button>
                );
              })}

              {kindFilter && (
                <div>
                  <button
                    onClick={() => setKindFilter('')}
                    className="w-full px-4 py-2 bg-slate-600 hover:bg-slate-500 rounded text-white text-sm font-medium transition"
                  >
                    Clear Filter
                  </button>
                </div>
              )}
            </div>

            {/* Failures List */}
            <div className="space-y-4">
              {filteredFailures.length === 0 ? (
                <div className="text-center p-12 text-slate-400">
                  {kindFilter ? 'No failures of this type' : 'No failures detected'}
                </div>
              ) : (
                filteredFailures.map((failure, idx) => {
                  const colors =
                    FAILURE_KIND_COLORS[failure.kind] || FAILURE_KIND_COLORS.unknown;

                  return (
                    <button
                      key={idx}
                      onClick={() =>
                        setSelectedFailure(selectedFailure === failure ? null : failure)
                      }
                      className={`w-full text-left border-2 ${colors.border} rounded-lg p-4 transition hover:opacity-90 ${
                        selectedFailure === failure ? colors.bg : 'bg-slate-700'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            <span
                              className={`px-3 py-1 rounded text-sm font-semibold ${colors.bg} ${colors.text}`}
                            >
                              {failure.kind.replace(/_/g, ' ').toUpperCase()}
                            </span>
                            <span className="text-slate-400 text-sm">
                              Page {failure.page_index}
                            </span>
                          </div>

                          <div className="text-slate-300 text-sm mb-2">
                            Region: {failure.region_id || 'N/A'}
                          </div>

                          <div className="text-slate-400 text-xs font-mono">
                            BBox: [{failure.bbox[0].toFixed(2)}, {failure.bbox[1].toFixed(2)},{' '}
                            {failure.bbox[2].toFixed(2)}, {failure.bbox[3].toFixed(2)}]
                          </div>
                        </div>

                        <div className="text-slate-400">
                          {selectedFailure === failure ? '▼' : '▶'}
                        </div>
                      </div>

                      {selectedFailure === failure && (
                        <div className="mt-4 pt-4 border-t border-slate-600 space-y-3">
                          <div>
                            <div className="text-slate-400 text-xs uppercase tracking-wide mb-2">
                              Evidence
                            </div>
                            <pre className="text-xs text-slate-300 bg-slate-800 p-3 rounded overflow-x-auto">
                              {JSON.stringify(failure.evidence, null, 2)}
                            </pre>
                          </div>

                          <div>
                            <div className="text-slate-400 text-xs uppercase tracking-wide mb-2">
                              Remediation
                            </div>
                            <div className="text-slate-200 text-sm bg-slate-800 p-3 rounded">
                              {failure.remediation}
                            </div>
                          </div>
                        </div>
                      )}
                    </button>
                  );
                })
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
