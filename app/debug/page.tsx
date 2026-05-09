/**
 * Debugging Dashboard
 *
 * Central hub for all debugging and inspection tools.
 * Provides navigation to artifact browser, trace viewer, failure analysis, and replay system.
 */

'use client';

import Link from 'next/link';

interface ToolCard {
  title: string;
  description: string;
  href: string;
  icon: string;
  color: string;
}

const tools: ToolCard[] = [
  {
    title: 'Artifact Browser',
    description: 'Browse and inspect intermediate artifacts generated during pipeline execution',
    href: '/artifacts',
    icon: '📁',
    color: 'from-blue-600 to-blue-700',
  },
  {
    title: 'Trace Viewer',
    description: 'View execution traces with stage, event, and artifact tracking',
    href: '/traces',
    icon: '🔍',
    color: 'from-purple-600 to-purple-700',
  },
  {
    title: 'Failure Analysis',
    description: 'Analyze parsing failures with classification and remediation suggestions',
    href: '/failures',
    icon: '⚠️',
    color: 'from-red-600 to-red-700',
  },
  {
    title: 'Replay System',
    description: 'Re-run pipeline stages from intermediate artifacts and compare results',
    href: '/replay',
    icon: '🔄',
    color: 'from-green-600 to-green-700',
  },
];

const concepts = [
  {
    title: 'Failure Taxonomy',
    items: [
      { kind: 'COLUMN_INVERSION', desc: 'Reading order skips columns due to geometry' },
      { kind: 'ORPHAN_HEADING', desc: 'Heading candidate not linked to any region' },
      { kind: 'OVERLAP_CORRUPTION', desc: 'Multiple regions share block IDs' },
      { kind: 'FRAGMENTED_PARAGRAPH', desc: 'Region split across unrelated blocks' },
      { kind: 'SIDEBAR_CONTAMINATION', desc: 'Sidebar text merged into main content' },
    ],
  },
  {
    title: 'Pipeline Stages',
    items: [
      { kind: 'Extraction', desc: 'Raw PDF parsing and text extraction' },
      { kind: 'Normalization', desc: 'Coordinate normalization and geometry fixing' },
      { kind: 'Ordering', desc: 'Reading-order reconstruction' },
      { kind: 'Grouping', desc: 'Region formation and block clustering' },
      { kind: 'Headings', desc: 'Section heading detection' },
    ],
  },
];

export default function DebuggingDashboard() {
  return (
    <div className="min-h-screen bg-gradient-to-b from-slate-900 to-slate-800">
      {/* Hero Section */}
      <div className="border-b border-slate-700 bg-gradient-to-r from-slate-900 via-slate-800 to-slate-900">
        <div className="max-w-7xl mx-auto px-6 py-12">
          <div className="text-center mb-8">
            <h1 className="text-5xl font-bold text-white mb-4">
              Debugging & Replay Infrastructure
            </h1>
            <p className="text-xl text-slate-300 max-w-2xl mx-auto">
              Make parsing failures <span className="text-green-400">visible</span>,{' '}
              <span className="text-yellow-400">replayable</span>, and{' '}
              <span className="text-purple-400">inspectable</span>
            </p>
          </div>

          <div className="grid grid-cols-3 gap-4 text-center text-sm">
            <div className="bg-slate-700 border border-slate-600 rounded-lg p-3">
              <div className="text-2xl font-bold text-green-400">100%</div>
              <div className="text-slate-400">Deterministic</div>
            </div>
            <div className="bg-slate-700 border border-slate-600 rounded-lg p-3">
              <div className="text-2xl font-bold text-blue-400">Full</div>
              <div className="text-slate-400">Traceability</div>
            </div>
            <div className="bg-slate-700 border border-slate-600 rounded-lg p-3">
              <div className="text-2xl font-bold text-purple-400">5+</div>
              <div className="text-slate-400">Failure Types</div>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-6 py-12">
        {/* Tools Grid */}
        <section className="mb-16">
          <h2 className="text-3xl font-bold text-white mb-8">Debugging Tools</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {tools.map((tool) => (
              <Link key={tool.href} href={tool.href}>
                <div className="h-full bg-gradient-to-br from-slate-700 to-slate-800 border border-slate-600 rounded-lg p-6 hover:border-slate-500 hover:shadow-lg hover:shadow-blue-500/10 transition cursor-pointer group">
                  <div className="flex items-start justify-between mb-4">
                    <span className="text-4xl">{tool.icon}</span>
                    <div className={`w-1 h-12 bg-gradient-to-b ${tool.color} rounded`}></div>
                  </div>
                  <h3 className="text-xl font-semibold text-white mb-2 group-hover:text-blue-400 transition">
                    {tool.title}
                  </h3>
                  <p className="text-slate-400 text-sm">{tool.description}</p>
                  <div className="mt-4 text-blue-400 text-sm font-medium">
                    Explore →
                  </div>
                </div>
              </Link>
            ))}
          </div>
        </section>

        {/* Concepts */}
        <section className="mb-16">
          <h2 className="text-3xl font-bold text-white mb-8">Key Concepts</h2>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {concepts.map((concept) => (
              <div
                key={concept.title}
                className="bg-slate-700 border border-slate-600 rounded-lg p-6"
              >
                <h3 className="text-xl font-semibold text-white mb-4">{concept.title}</h3>
                <div className="space-y-3">
                  {concept.items.map((item, idx) => (
                    <div key={idx} className="flex gap-3">
                      <div className="flex-shrink-0 w-2 h-2 bg-slate-400 rounded-full mt-2"></div>
                      <div>
                        <div className="font-mono text-sm text-slate-300 font-semibold">
                          {item.kind}
                        </div>
                        <div className="text-xs text-slate-400">{item.desc}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* Architecture */}
        <section className="mb-16">
          <h2 className="text-3xl font-bold text-white mb-8">System Architecture</h2>
          <div className="bg-slate-700 border border-slate-600 rounded-lg p-8">
            <div className="space-y-6 text-slate-300 text-sm leading-relaxed">
              <div>
                <h4 className="font-semibold text-white mb-2">🔧 Replay Engine</h4>
                <p>
                  Re-run any pipeline stage from intermediate artifacts. Supports extraction,
                  normalization, ordering, and grouping stages. Compare before/after states with
                  structured diffs.
                </p>
              </div>

              <div>
                <h4 className="font-semibold text-white mb-2">🏷️ Failure Taxonomy</h4>
                <p>
                  Classify parsing failures into 5 types: column inversion, orphan headings,
                  overlap corruption, fragmented paragraphs, and sidebar contamination. Each
                  failure includes evidence and remediation suggestions.
                </p>
              </div>

              <div>
                <h4 className="font-semibold text-white mb-2">✓ Deterministic Validation</h4>
                <p>
                  Verify that pipeline stages produce identical outputs across multiple runs.
                  Parser fingerprinting ensures version stability. All artifacts store raw and
                  normalized coordinates for debugging.
                </p>
              </div>

              <div>
                <h4 className="font-semibold text-white mb-2">📸 Snapshot System</h4>
                <p>
                  Save document snapshots at any point and compare them to detect regressions.
                  Detailed diff reports show regions added/removed/modified, confidence shifts,
                  and trace additions.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Quick Start */}
        <section>
          <h2 className="text-3xl font-bold text-white mb-8">Quick Start</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
            <div className="bg-slate-700 border border-slate-600 rounded-lg p-6">
              <h3 className="font-semibold text-white mb-4">1. Browse Artifacts</h3>
              <ol className="space-y-2 text-sm text-slate-300">
                <li>Go to <Link href="/artifacts" className="text-blue-400 hover:underline">Artifact Browser</Link></li>
                <li>Select a document artifact</li>
                <li>Review JSON structure and metadata</li>
                <li>Check file sizes and timestamps</li>
              </ol>
            </div>

            <div className="bg-slate-700 border border-slate-600 rounded-lg p-6">
              <h3 className="font-semibold text-white mb-4">2. View Traces</h3>
              <ol className="space-y-2 text-sm text-slate-300">
                <li>Go to <Link href="/traces" className="text-blue-400 hover:underline">Trace Viewer</Link></li>
                <li>Filter by stage, document, or event type</li>
                <li>Click trace to see details</li>
                <li>Track artifact flow and dependencies</li>
              </ol>
            </div>

            <div className="bg-slate-700 border border-slate-600 rounded-lg p-6">
              <h3 className="font-semibold text-white mb-4">3. Analyze Failures</h3>
              <ol className="space-y-2 text-sm text-slate-300">
                <li>Go to <Link href="/failures" className="text-blue-400 hover:underline">Failure Analysis</Link></li>
                <li>Enter document ID</li>
                <li>Review classified failures</li>
                <li>Check evidence and remediation</li>
              </ol>
            </div>

            <div className="bg-slate-700 border border-slate-600 rounded-lg p-6">
              <h3 className="font-semibold text-white mb-4">4. Replay Stages</h3>
              <ol className="space-y-2 text-sm text-slate-300">
                <li>Go to <Link href="/replay" className="text-blue-400 hover:underline">Replay System</Link></li>
                <li>Select document and stage</li>
                <li>Provide artifact filename</li>
                <li>Compare before/after changes</li>
              </ol>
            </div>
          </div>
        </section>
      </div>

      {/* Footer */}
      <div className="border-t border-slate-700 mt-16 py-8">
        <div className="max-w-7xl mx-auto px-6 text-center text-slate-400 text-sm">
          <p>
            Resume Structure Reconstruction Engine • Debugging Infrastructure • v0.1.0
          </p>
        </div>
      </div>
    </div>
  );
}
