"use client";

import { useState, useEffect } from "react";
import { getArchitectureGraph } from "@/lib/api";
import MermaidChart from "./MermaidChart";

export default function ArchitectureVisualizer({ repoId }: { repoId: number }) {
  const [graphStr, setGraphStr] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    async function fetchGraph() {
      try {
        setLoading(true);
        const data = await getArchitectureGraph(repoId);
        setGraphStr(data.mermaid_graph);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    fetchGraph();
  }, [repoId]);

  if (loading) {
    return (
      <div className="flex flex-col h-[600px] bg-white rounded-xl shadow-sm border border-slate-200 items-center justify-center p-6 text-slate-500 animate-pulse">
        <p className="text-xl font-medium">🏗️ Mapping up to 100 dependencies...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex flex-col h-[600px] bg-white rounded-xl shadow-sm border border-red-200 p-6 text-red-600">
        <p>Error: {error}</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-[600px] bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
      <div className="p-4 bg-slate-50 border-b border-slate-200">
        <h2 className="text-lg font-semibold text-slate-800">Dependency Architecture</h2>
        <p className="text-sm text-slate-500">Auto-generated diagram of cross-file imports and relationships.</p>
      </div>
      <div className="flex-1 overflow-auto p-6">
        <MermaidChart chart={graphStr} />
      </div>
    </div>
  );
}