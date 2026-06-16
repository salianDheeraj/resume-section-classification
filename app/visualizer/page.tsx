"use client";

import React, { useState } from "react";

type MetricList = {
  text: string;
  probability: number;
};

type VisualizerResponse = {
  pdf_base64: string;
  metrics: {
    total_blocks: number;
    predicted_headings: number;
    average_confidence: number;
  };
  high_confidence: MetricList[];
  uncertain_candidates: MetricList[];
  low_confidence: MetricList[];
};

export default function VisualizerPage() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<VisualizerResponse | null>(null);

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      setFile(e.dataTransfer.files[0]);
      setError(null);
    }
  };

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);

    const formData = new FormData();
    formData.append("pdf_file", file);

    try {
      const res = await fetch("http://localhost:8000/api/visualizer/upload", {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errorText = await res.text();
        let errorMessage = "Failed to process PDF";
        try {
          const errData = JSON.parse(errorText);
          errorMessage = errData.detail || errorMessage;
        } catch (e) {
          errorMessage = errorText || errorMessage;
        }
        throw new Error(errorMessage);
      }

      const data: VisualizerResponse = await res.json();
      setResult(data);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900 font-sans">
      {/* Left Pane - Upload / PDF Viewer */}
      <div className="flex-1 flex flex-col border-r border-slate-200">
        <header className="px-6 py-4 border-b border-slate-200 bg-white">
          <h1 className="text-xl font-semibold tracking-tight">Heading Detection Visualizer</h1>
          <p className="text-sm text-slate-500">Upload a resume to instantly see model predictions</p>
        </header>

        <main className="flex-1 overflow-auto bg-slate-100 flex items-center justify-center p-8">
          {!result && !loading && (
            <div
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDrop}
              className="w-full max-w-lg p-12 border-2 border-dashed border-slate-300 rounded-2xl bg-white text-center hover:border-blue-500 hover:bg-blue-50 transition"
            >
              <div className="mx-auto h-12 w-12 text-slate-400 mb-4 flex items-center justify-center">
                <svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M12 12v9"/><path d="m16 16-4-4-4 4"/></svg>
              </div>
              <p className="text-lg font-medium">Drag & Drop a PDF here</p>
              <p className="text-sm text-slate-500 mt-1 mb-6">or click to browse</p>
              
              <input 
                type="file" 
                accept="application/pdf"
                className="hidden" 
                id="file-upload" 
                onChange={(e) => {
                  if (e.target.files?.[0]) {
                    setFile(e.target.files[0]);
                    setError(null);
                  }
                }}
              />
              <label 
                htmlFor="file-upload" 
                className="bg-blue-600 text-white px-6 py-2 rounded-lg cursor-pointer hover:bg-blue-700 font-medium"
              >
                Select File
              </label>

              {file && (
                <div className="mt-6 flex items-center justify-center gap-2 text-sm font-medium text-slate-700 bg-slate-100 py-2 rounded-lg">
                  <span className="h-4 w-4">📄</span>
                  {file.name}
                </div>
              )}

              {file && (
                <button
                  onClick={handleUpload}
                  className="mt-4 w-full bg-slate-900 text-white py-2 rounded-lg font-semibold hover:bg-slate-800"
                >
                  Analyze Resume
                </button>
              )}
            </div>
          )}

          {loading && (
            <div className="text-center">
              <div className="h-10 w-10 animate-spin text-blue-600 mx-auto mb-4 border-4 border-blue-200 border-t-blue-600 rounded-full" />
              <p className="text-lg font-medium animate-pulse">Running Extraction Pipeline...</p>
              <p className="text-sm text-slate-500 mt-1">Extracting layout, extracting features, running CatBoost inference...</p>
            </div>
          )}

          {error && (
            <div className="bg-red-50 text-red-700 p-6 rounded-xl max-w-lg text-center border border-red-200">
              <div className="mx-auto h-10 w-10 mb-2 flex items-center justify-center text-red-500">
                <svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/></svg>
              </div>
              <h3 className="font-semibold text-lg mb-1">Error Processing PDF</h3>
              <p className="text-sm">{error}</p>
              <button 
                onClick={() => setError(null)} 
                className="mt-4 bg-red-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-red-700"
              >
                Try Again
              </button>
            </div>
          )}

          {result && !loading && (
            <div className="w-full h-full shadow-2xl rounded-xl overflow-hidden bg-white">
              <object
                data={`data:application/pdf;base64,${result.pdf_base64}`}
                type="application/pdf"
                className="w-full h-full"
              >
                <p>Unable to display PDF. Please check your browser settings.</p>
              </object>
            </div>
          )}
        </main>
      </div>

      {/* Right Pane - Metrics Dashboard */}
      {result && (
        <div className="w-96 bg-white flex flex-col border-l border-slate-200 shadow-xl z-10">
          <div className="p-6 border-b border-slate-100">
            <h2 className="text-lg font-bold mb-4 flex justify-between items-center">
              Forensic Summary
              <button 
                onClick={() => { setResult(null); setFile(null); }} 
                className="text-xs font-semibold bg-slate-100 hover:bg-slate-200 px-3 py-1.5 rounded-lg text-slate-700"
              >
                Start Over
              </button>
            </h2>
            <div className="grid grid-cols-2 gap-4">
              <div className="bg-slate-50 p-3 rounded-xl border border-slate-100">
                <p className="text-xs text-slate-500 font-semibold uppercase">Total Blocks</p>
                <p className="text-2xl font-black text-slate-800">{result.metrics.total_blocks}</p>
              </div>
              <div className="bg-blue-50 p-3 rounded-xl border border-blue-100">
                <p className="text-xs text-blue-600 font-semibold uppercase">Headings</p>
                <p className="text-2xl font-black text-blue-700">{result.metrics.predicted_headings}</p>
              </div>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-6 space-y-8">
            <section>
              <h3 className="text-sm font-bold uppercase tracking-wider text-green-700 mb-3 flex items-center gap-2">
                <span className="text-green-600">✓</span> High Confidence ({'>'}80%)
              </h3>
              <ul className="space-y-2">
                {result.high_confidence.map((item, idx) => (
                  <li key={idx} className="flex justify-between items-start text-sm p-2 rounded-lg bg-green-50/50 border border-green-100">
                    <span className="font-medium text-slate-800 truncate pr-2">{item.text}</span>
                    <span className="font-mono text-green-700 font-semibold bg-green-100 px-1.5 rounded">{(item.probability * 100).toFixed(0)}%</span>
                  </li>
                ))}
                {result.high_confidence.length === 0 && <p className="text-sm text-slate-500 italic">No high confidence predictions.</p>}
              </ul>
            </section>

            <section>
              <h3 className="text-sm font-bold uppercase tracking-wider text-yellow-700 mb-3 flex items-center gap-2">
                <span className="text-yellow-600">⚠</span> Uncertain (40% - 60%)
              </h3>
              <ul className="space-y-2">
                {result.uncertain_candidates.map((item, idx) => (
                  <li key={idx} className="flex justify-between items-start text-sm p-2 rounded-lg bg-yellow-50/50 border border-yellow-100">
                    <span className="font-medium text-slate-800 truncate pr-2">{item.text}</span>
                    <span className="font-mono text-yellow-700 font-semibold bg-yellow-100 px-1.5 rounded">{(item.probability * 100).toFixed(0)}%</span>
                  </li>
                ))}
                {result.uncertain_candidates.length === 0 && <p className="text-sm text-slate-500 italic">No uncertain predictions.</p>}
              </ul>
            </section>

            <section>
              <h3 className="text-sm font-bold uppercase tracking-wider text-slate-500 mb-3">
                Low Confidence Candidates
              </h3>
              <ul className="space-y-2">
                {result.low_confidence.map((item, idx) => (
                  <li key={idx} className="flex justify-between items-start text-sm p-2 rounded-lg bg-slate-50 border border-slate-200 opacity-75">
                    <span className="font-medium text-slate-600 truncate pr-2">{item.text}</span>
                    <span className="font-mono text-slate-500 font-semibold">{(item.probability * 100).toFixed(0)}%</span>
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </div>
      )}
    </div>
  );
}
