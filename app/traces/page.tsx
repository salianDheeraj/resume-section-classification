/**
 * Trace Viewer
 *
 * UI for inspecting parse traces and understanding pipeline execution flow.
 *
 * Features:
 * - Timeline view of parse events
 * - Filter by stage, document_id, event type
 * - Input/output artifact tracking
 * - Execution DAG visualization
 * - Event details inspection
 */

'use client';

import { useEffect, useState } from 'react';

interface TraceRecord {
  trace_id: string;
  document_id: string;
  stage: string;
  event: string;
  created_at: string;
  input_artifacts: string[];
  output_artifacts: string[];
  details: Record<string, unknown>;
}

interface TraceViewerResponse {
  traces: TraceRecord[];
  total_count: number;
  filtered_by?: Record<string, unknown>;
}

export default function TraceViewerPage() {
  const [traces, setTraces] = useState<TraceRecord[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedTrace, setSelectedTrace] = useState<TraceRecord | null>(null);

  // Filters
  const [stageFilter, setStageFilter] = useState('');
  const [documentFilter, setDocumentFilter] = useState('');
  const [eventFilter, setEventFilter] = useState('');

  // Load traces on mount and filter changes
  useEffect(() => {
    loadTraces();
  }, [stageFilter, documentFilter, eventFilter]);

  async function loadTraces() {
    try {
      setLoading(true);
      setError(null);

      const url = new URL('/api/debug/traces', window.location.origin);
      if (stageFilter) url.searchParams.append('stage', stageFilter);
      if (documentFilter) url.searchParams.append('document_id', documentFilter);
      if (eventFilter) url.searchParams.append('event', eventFilter);

      const response = await fetch(url.toString());
      if (!response.ok) {
        throw new Error(`Failed to load traces: ${response.statusText}`);
      }

      const data: TraceViewerResponse = await response.json();
      setTraces(data.traces || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  const stages = Array.from(new Set(traces.map((t) => t.stage)));
  const documents = Array.from(new Set(traces.map((t) => t.document_id)));
  const events = Array.from(new Set(traces.map((t) => t.event)));

  const formatDate = (dateStr: string) => {
    try {
      return new Date(dateStr).toLocaleString();
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-900 to-slate-800">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-white mb-2">Trace Viewer</h1>
          <p className="text-slate-300">
            Inspect pipeline execution traces and understand the flow of document processing
          </p>
        </div>

        {/* Filters */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
          <div>
            <label className="block text-sm font-medium text-slate-300 mb-2">Stage</label>
            <select
              value={stageFilter}
              onChange={(e) => setStageFilter(e.target.value)}
              className="w-full px-3 py-2 bg-slate-700 border border-slate-600 rounded text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Stages</option>
              {stages.map((stage) => (
                <option key={stage} value={stage}>
                  {stage}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-300 mb-2">Document</label>
            <select
              value={documentFilter}
              onChange={(e) => setDocumentFilter(e.target.value)}
              className="w-full px-3 py-2 bg-slate-700 border border-slate-600 rounded text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Documents</option>
              {documents.slice(0, 20).map((doc) => (
                <option key={doc} value={doc}>
                  {doc.substring(0, 12)}...
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-300 mb-2">Event</label>
            <select
              value={eventFilter}
              onChange={(e) => setEventFilter(e.target.value)}
              className="w-full px-3 py-2 bg-slate-700 border border-slate-600 rounded text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Events</option>
              {events.map((event) => (
                <option key={event} value={event}>
                  {event}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end">
            <button
              onClick={() => {
                setStageFilter('');
                setDocumentFilter('');
                setEventFilter('');
              }}
              className="w-full px-4 py-2 bg-slate-600 hover:bg-slate-500 rounded text-white font-medium transition"
            >
              Clear Filters
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-900 border border-red-700 rounded text-red-200">
            {error}
          </div>
        )}

        {/* Traces Table */}
        <div className="bg-slate-700 border border-slate-600 rounded-lg overflow-hidden">
          <div className="p-4 bg-slate-800 border-b border-slate-600">
            <h2 className="text-lg font-semibold text-white">Traces ({traces.length})</h2>
          </div>

          <div className="overflow-x-auto">
            {loading ? (
              <div className="p-8 text-center text-slate-400">Loading traces...</div>
            ) : traces.length === 0 ? (
              <div className="p-8 text-center text-slate-400">No traces found</div>
            ) : (
              <table className="w-full text-sm">
                <thead className="bg-slate-800 border-b border-slate-600 sticky top-0">
                  <tr>
                    <th className="px-4 py-3 text-left font-semibold text-slate-200">
                      Stage
                    </th>
                    <th className="px-4 py-3 text-left font-semibold text-slate-200">
                      Event
                    </th>
                    <th className="px-4 py-3 text-left font-semibold text-slate-200">
                      Document ID
                    </th>
                    <th className="px-4 py-3 text-left font-semibold text-slate-200">
                      Time
                    </th>
                    <th className="px-4 py-3 text-left font-semibold text-slate-200">
                      Artifacts
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {traces.map((trace) => (
                    <tr
                      key={trace.trace_id}
                      onClick={() => setSelectedTrace(trace)}
                      className={`border-b border-slate-600 hover:bg-slate-600 cursor-pointer transition ${
                        selectedTrace?.trace_id === trace.trace_id ? 'bg-blue-700' : ''
                      }`}
                    >
                      <td className="px-4 py-3 text-slate-200">
                        <span className="bg-slate-600 px-2 py-1 rounded text-xs font-medium">
                          {trace.stage}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-slate-200">{trace.event}</td>
                      <td className="px-4 py-3 text-slate-300 font-mono text-xs">
                        {trace.document_id.substring(0, 12)}...
                      </td>
                      <td className="px-4 py-3 text-slate-400 text-xs">
                        {formatDate(trace.created_at)}
                      </td>
                      <td className="px-4 py-3 text-slate-400 text-xs">
                        {trace.input_artifacts.length > 0 && (
                          <span className="text-green-400">in: {trace.input_artifacts.length}</span>
                        )}
                        {trace.input_artifacts.length > 0 && trace.output_artifacts.length > 0 && (
                          <span className="mx-1">•</span>
                        )}
                        {trace.output_artifacts.length > 0 && (
                          <span className="text-yellow-400">out: {trace.output_artifacts.length}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        {/* Details Panel */}
        {selectedTrace && (
          <div className="mt-6 bg-slate-700 border border-slate-600 rounded-lg overflow-hidden">
            <div className="p-4 bg-slate-800 border-b border-slate-600">
              <h3 className="text-lg font-semibold text-white">Trace Details</h3>
            </div>

            <div className="p-6 grid grid-cols-2 gap-6">
              <div>
                <h4 className="font-semibold text-slate-200 mb-4">Metadata</h4>
                <div className="space-y-3 text-sm">
                  <div>
                    <div className="text-slate-400">Trace ID</div>
                    <div className="text-slate-200 font-mono break-all">{selectedTrace.trace_id}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Document ID</div>
                    <div className="text-slate-200 font-mono break-all">{selectedTrace.document_id}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Stage</div>
                    <div className="text-slate-200">{selectedTrace.stage}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Event</div>
                    <div className="text-slate-200">{selectedTrace.event}</div>
                  </div>
                  <div>
                    <div className="text-slate-400">Created At</div>
                    <div className="text-slate-200">{formatDate(selectedTrace.created_at)}</div>
                  </div>
                </div>
              </div>

              <div>
                <h4 className="font-semibold text-slate-200 mb-4">Artifacts</h4>
                <div className="space-y-4 text-sm">
                  {selectedTrace.input_artifacts.length > 0 && (
                    <div>
                      <div className="text-slate-400 mb-2">Input Artifacts</div>
                      <div className="space-y-1">
                        {selectedTrace.input_artifacts.map((artifact, i) => (
                          <div
                            key={i}
                            className="text-slate-300 font-mono bg-slate-800 px-2 py-1 rounded truncate"
                          >
                            {artifact}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  {selectedTrace.output_artifacts.length > 0 && (
                    <div>
                      <div className="text-slate-400 mb-2">Output Artifacts</div>
                      <div className="space-y-1">
                        {selectedTrace.output_artifacts.map((artifact, i) => (
                          <div
                            key={i}
                            className="text-slate-300 font-mono bg-slate-800 px-2 py-1 rounded truncate"
                          >
                            {artifact}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {Object.keys(selectedTrace.details).length > 0 && (
              <div className="p-4 bg-slate-800 border-t border-slate-600">
                <h4 className="font-semibold text-slate-200 mb-3">Details</h4>
                <pre className="text-xs text-slate-300 font-mono bg-slate-900 p-3 rounded overflow-x-auto">
                  {JSON.stringify(selectedTrace.details, null, 2)}
                </pre>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
