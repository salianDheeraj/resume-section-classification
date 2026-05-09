/**
 * Replay Visualization
 *
 * UI for replaying and visualizing intermediate pipeline stages.
 *
 * Features:
 * - Re-run stages from intermediate artifacts
 * - Compare before/after states
 * - Highlight changes with color coding
 * - Show what changed between stages
 */

'use client';

import { useEffect, useState } from 'react';

interface ReplayRequest {
  document_id: string;
  stage_name: string;
  artifact_name: string;
}

interface ReplayResponse {
  success: boolean;
  stage_name: string;
  document_id: string;
  message: string;
  diff?: {
    added_regions: number;
    removed_regions: number;
    modified_regions: number;
    added_unknown_regions: number;
    removed_unknown_regions: number;
    added_traces: number;
    confidence_shifts: Array<{
      region_id: string;
      old: number | null;
      new: number | null;
    }>;
  };
}

export default function ReplayVisualizationPage() {
  const [documentId, setDocumentId] = useState('');
  const [stageName, setStageName] = useState('normalization');
  const [artifactName, setArtifactName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ReplayResponse | null>(null);

  const stages = ['normalization', 'ordering', 'grouping'];

  async function handleReplay() {
    if (!documentId || !stageName || !artifactName) {
      setError('Please fill in all fields');
      return;
    }

    try {
      setLoading(true);
      setError(null);

      const response = await fetch('/api/debug/replay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          document_id: documentId,
          stage_name: stageName,
          artifact_name: artifactName,
        } as ReplayRequest),
      });

      if (!response.ok) {
        throw new Error(`Replay failed: ${response.statusText}`);
      }

      const data: ReplayResponse = await response.json();
      setResult(data);

      if (!data.success) {
        setError(data.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-900 to-slate-800">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-white mb-2">Replay Visualization</h1>
          <p className="text-slate-300">
            Re-run pipeline stages and analyze changes between snapshots
          </p>
        </div>

        {/* Replay Controls */}
        <div className="bg-slate-700 border border-slate-600 rounded-lg p-6 mb-6">
          <h2 className="text-xl font-semibold text-white mb-4">Replay Stage</h2>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-2">
                Document ID
              </label>
              <input
                type="text"
                placeholder="doc_..."
                value={documentId}
                onChange={(e) => setDocumentId(e.target.value)}
                className="w-full px-3 py-2 bg-slate-600 border border-slate-500 rounded text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-300 mb-2">
                Stage
              </label>
              <select
                value={stageName}
                onChange={(e) => setStageName(e.target.value)}
                className="w-full px-3 py-2 bg-slate-600 border border-slate-500 rounded text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                {stages.map((stage) => (
                  <option key={stage} value={stage}>
                    {stage}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-slate-300 mb-2">
                Artifact Name
              </label>
              <input
                type="text"
                placeholder="stage2_normalized.json"
                value={artifactName}
                onChange={(e) => setArtifactName(e.target.value)}
                className="w-full px-3 py-2 bg-slate-600 border border-slate-500 rounded text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
            </div>

            <div className="flex items-end">
              <button
                onClick={handleReplay}
                disabled={loading || !documentId || !stageName || !artifactName}
                className="w-full px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-600 rounded text-white font-medium transition"
              >
                {loading ? 'Replaying...' : 'Replay'}
              </button>
            </div>
          </div>

          {error && (
            <div className="p-3 bg-red-900 border border-red-700 rounded text-red-200 text-sm">
              {error}
            </div>
          )}
        </div>

        {/* Results */}
        {result && (
          <div className="space-y-6">
            {/* Status Card */}
            <div
              className={`border-2 rounded-lg p-6 ${
                result.success
                  ? 'bg-green-900 border-green-700'
                  : 'bg-red-900 border-red-700'
              }`}
            >
              <div className="flex items-center justify-between mb-2">
                <h3
                  className={`text-xl font-semibold ${
                    result.success ? 'text-green-200' : 'text-red-200'
                  }`}
                >
                  {result.success ? '✓ Replay Successful' : '✗ Replay Failed'}
                </h3>
                <span className="text-sm opacity-75">
                  Stage: <span className="font-mono font-semibold">{result.stage_name}</span>
                </span>
              </div>
              <p
                className={`text-sm ${
                  result.success ? 'text-green-300' : 'text-red-300'
                }`}
              >
                {result.message}
              </p>
            </div>

            {/* Changes Summary */}
            {result.success && result.diff && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                {/* Regions Changes */}
                <div className="bg-slate-700 border border-slate-600 rounded-lg p-4">
                  <h4 className="font-semibold text-slate-200 mb-3">Regions</h4>
                  <div className="space-y-2 text-sm">
                    <div>
                      <span className="text-slate-400">Added:</span>
                      <span className="ml-2 text-green-400 font-semibold">
                        {result.diff.added_regions}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400">Removed:</span>
                      <span className="ml-2 text-red-400 font-semibold">
                        {result.diff.removed_regions}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400">Modified:</span>
                      <span className="ml-2 text-yellow-400 font-semibold">
                        {result.diff.modified_regions}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Unknown Regions */}
                <div className="bg-slate-700 border border-slate-600 rounded-lg p-4">
                  <h4 className="font-semibold text-slate-200 mb-3">Unknown Regions</h4>
                  <div className="space-y-2 text-sm">
                    <div>
                      <span className="text-slate-400">Added:</span>
                      <span className="ml-2 text-green-400 font-semibold">
                        {result.diff.added_unknown_regions}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400">Removed:</span>
                      <span className="ml-2 text-red-400 font-semibold">
                        {result.diff.removed_unknown_regions}
                      </span>
                    </div>
                    <div>
                      <span className="text-slate-400">Traces Added:</span>
                      <span className="ml-2 text-purple-400 font-semibold">
                        {result.diff.added_traces}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Confidence Shifts */}
                <div className="bg-slate-700 border border-slate-600 rounded-lg p-4">
                  <h4 className="font-semibold text-slate-200 mb-3">Confidence Changes</h4>
                  <div className="text-sm">
                    {result.diff.confidence_shifts.length > 0 ? (
                      <div className="space-y-2 max-h-32 overflow-y-auto">
                        {result.diff.confidence_shifts.slice(0, 5).map((shift, i) => (
                          <div key={i} className="text-xs">
                            <div className="text-slate-400 truncate">
                              {shift.region_id.substring(0, 12)}...
                            </div>
                            <div className="text-slate-500">
                              {shift.old?.toFixed(2)} →{' '}
                              <span
                                className={
                                  shift.new && shift.old && shift.new > shift.old
                                    ? 'text-green-400'
                                    : 'text-red-400'
                                }
                              >
                                {shift.new?.toFixed(2)}
                              </span>
                            </div>
                          </div>
                        ))}
                        {result.diff.confidence_shifts.length > 5 && (
                          <div className="text-slate-400">
                            +{result.diff.confidence_shifts.length - 5} more
                          </div>
                        )}
                      </div>
                    ) : (
                      <div className="text-slate-400">No changes</div>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Info Section */}
        <div className="mt-8 bg-slate-700 border border-slate-600 rounded-lg p-6">
          <h3 className="text-lg font-semibold text-white mb-4">How to Use</h3>
          <div className="space-y-2 text-slate-300 text-sm">
            <p>
              1. Find the <strong>Document ID</strong> from your parsed resume in the artifacts
              browser
            </p>
            <p>
              2. Select the <strong>Stage</strong> you want to replay (normalization, ordering,
              or grouping)
            </p>
            <p>
              3. Find the intermediate artifact filename (e.g., <code>stage2_normalized.json</code>)
              from the artifact browser
            </p>
            <p>4. Click "Replay" to re-run the stage and see what changed</p>
            <p>
              5. Use the comparison results to debug the pipeline or validate changes between
              runs
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
