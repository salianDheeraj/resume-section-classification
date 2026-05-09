/**
 * Artifact Browser
 *
 * UI for browsing, searching, and previewing intermediate artifacts
 * generated during resume parsing pipeline execution.
 *
 * Features:
 * - Directory tree of artifacts by kind
 * - JSON preview with syntax highlighting
 * - Search and filtering
 * - File metadata (size, creation time)
 */

'use client';

import { useEffect, useState } from 'react';

interface ArtifactInfo {
  name: string;
  kind: string;
  size_bytes: number;
  path: string;
  created_at?: number;
}

interface ArtifactContent {
  [key: string]: unknown;
}

export default function ArtifactBrowserPage() {
  const [artifacts, setArtifacts] = useState<ArtifactInfo[]>([]);
  const [selectedArtifact, setSelectedArtifact] = useState<ArtifactInfo | null>(null);
  const [content, setContent] = useState<ArtifactContent | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [kindFilter, setKindFilter] = useState<string>('');
  const [searchTerm, setSearchTerm] = useState('');

  // Load artifact list on mount
  useEffect(() => {
    loadArtifacts();
  }, [kindFilter]);

  async function loadArtifacts() {
    try {
      setLoading(true);
      setError(null);

      const url = new URL('/api/debug/artifacts', window.location.origin);
      if (kindFilter) {
        url.searchParams.append('kind', kindFilter);
      }

      const response = await fetch(url.toString());
      if (!response.ok) {
        throw new Error(`Failed to load artifacts: ${response.statusText}`);
      }

      const data = await response.json();
      setArtifacts(data.artifacts || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  async function loadArtifactContent(artifact: ArtifactInfo) {
    try {
      setLoading(true);
      setError(null);

      const response = await fetch(
        `/api/debug/artifacts/${encodeURIComponent(artifact.name)}?kind=${artifact.kind}`
      );

      if (!response.ok) {
        throw new Error(`Failed to load artifact: ${response.statusText}`);
      }

      const data = await response.json();
      setContent(data);
      setSelectedArtifact(artifact);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error');
    } finally {
      setLoading(false);
    }
  }

  const filteredArtifacts = artifacts.filter((a) =>
    a.name.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const artifactsByKind: Record<string, ArtifactInfo[]> = {};
  filteredArtifacts.forEach((a) => {
    if (!artifactsByKind[a.kind]) {
      artifactsByKind[a.kind] = [];
    }
    artifactsByKind[a.kind].push(a);
  });

  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B';
    const k = 1024;
    const sizes = ['B', 'KB', 'MB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round((bytes / Math.pow(k, i)) * 100) / 100 + ' ' + sizes[i];
  };

  const formatDate = (timestamp?: number) => {
    if (!timestamp) return 'N/A';
    return new Date(timestamp * 1000).toLocaleString();
  };

  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-900 to-slate-800">
      <div className="max-w-7xl mx-auto p-6">
        {/* Header */}
        <div className="mb-8">
          <h1 className="text-4xl font-bold text-white mb-2">Artifact Browser</h1>
          <p className="text-slate-300">
            Browse and inspect intermediate artifacts from the parsing pipeline
          </p>
        </div>

        {/* Controls */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          <div>
            <label className="block text-sm font-medium text-slate-300 mb-2">
              Filter by Kind
            </label>
            <select
              value={kindFilter}
              onChange={(e) => setKindFilter(e.target.value)}
              className="w-full px-3 py-2 bg-slate-700 border border-slate-600 rounded text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All Kinds</option>
              <option value="raw">Raw</option>
              <option value="normalized">Normalized</option>
              <option value="traces">Traces</option>
              <option value="overlays">Overlays</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-sm font-medium text-slate-300 mb-2">
              Search Artifacts
            </label>
            <input
              type="text"
              placeholder="Search by filename..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="w-full px-3 py-2 bg-slate-700 border border-slate-600 rounded text-white placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-red-900 border border-red-700 rounded text-red-200">
            {error}
          </div>
        )}

        {/* Main content */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left: Artifact list */}
          <div className="lg:col-span-1">
            <div className="bg-slate-700 border border-slate-600 rounded-lg overflow-hidden">
              <div className="p-4 bg-slate-800 border-b border-slate-600">
                <h2 className="text-lg font-semibold text-white">Artifacts</h2>
                <p className="text-sm text-slate-400">{filteredArtifacts.length} total</p>
              </div>

              <div className="max-h-96 overflow-y-auto">
                {loading ? (
                  <div className="p-4 text-slate-400 text-center">Loading...</div>
                ) : filteredArtifacts.length === 0 ? (
                  <div className="p-4 text-slate-400 text-center">No artifacts found</div>
                ) : (
                  Object.entries(artifactsByKind).map(([kind, items]) => (
                    <div key={kind}>
                      <div className="px-4 py-2 bg-slate-750 border-t border-slate-600 text-xs font-semibold text-slate-300 uppercase tracking-wide">
                        {kind}
                      </div>
                      {items.map((artifact) => (
                        <button
                          key={artifact.path}
                          onClick={() => loadArtifactContent(artifact)}
                          className={`w-full text-left px-4 py-2 border-b border-slate-600 hover:bg-slate-600 transition ${
                            selectedArtifact?.path === artifact.path
                              ? 'bg-blue-700 text-white'
                              : 'text-slate-300'
                          }`}
                        >
                          <div className="truncate font-mono text-sm">{artifact.name}</div>
                          <div className="text-xs text-slate-400 mt-1">
                            {formatBytes(artifact.size_bytes)}
                          </div>
                        </button>
                      ))}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Right: Content preview */}
          <div className="lg:col-span-2">
            <div className="bg-slate-700 border border-slate-600 rounded-lg overflow-hidden">
              {selectedArtifact ? (
                <>
                  <div className="p-4 bg-slate-800 border-b border-slate-600">
                    <h2 className="text-lg font-semibold text-white break-all">
                      {selectedArtifact.name}
                    </h2>
                    <div className="grid grid-cols-2 gap-2 mt-2 text-sm text-slate-400">
                      <div>Kind: {selectedArtifact.kind}</div>
                      <div>Size: {formatBytes(selectedArtifact.size_bytes)}</div>
                      <div>Created: {formatDate(selectedArtifact.created_at)}</div>
                      <div>Path: {selectedArtifact.path}</div>
                    </div>
                  </div>

                  {loading ? (
                    <div className="p-8 text-center text-slate-400">Loading content...</div>
                  ) : content ? (
                    <div className="p-4 max-h-96 overflow-auto">
                      <pre className="text-xs text-slate-200 font-mono bg-slate-800 p-3 rounded border border-slate-600 overflow-x-auto">
                        {JSON.stringify(content, null, 2)}
                      </pre>
                    </div>
                  ) : (
                    <div className="p-8 text-center text-slate-400">No content</div>
                  )}
                </>
              ) : (
                <div className="h-96 flex items-center justify-center text-slate-400">
                  Select an artifact to view its contents
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
