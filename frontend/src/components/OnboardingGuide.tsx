"use client";

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { generateOnboardingGuide } from "@/lib/api";

export default function OnboardingGuide({ repoId }: { repoId: number }) {
  const [guide, setGuide] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [hasGenerated, setHasGenerated] = useState(false);

  const handleGenerate = async () => {
    try {
      setLoading(true);
      setError("");
      const data = await generateOnboardingGuide(repoId);
      setGuide(data.guide);
      setHasGenerated(true);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[600px] bg-white rounded-xl shadow-sm border border-slate-200 overflow-hidden">
      <div className="p-4 bg-slate-50 border-b border-slate-200 flex items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-800">Developer Onboarding Guide</h2>
          <p className="text-sm text-slate-500">
            A grounded architectural summary built from the indexed code, dependencies, and commit history.
          </p>
        </div>
        <button
          onClick={handleGenerate}
          disabled={loading}
          className="px-4 py-2 bg-blue-600 text-white text-sm font-semibold rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors shrink-0"
        >
          {loading ? "Generating..." : hasGenerated ? "Regenerate" : "Generate Guide"}
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-6">
        {error && (
          <p className="text-red-600 bg-red-50 p-4 rounded-lg border border-red-200 mb-4">
            {error}
          </p>
        )}

        {loading && (
          <div className="flex flex-col items-center justify-center h-full text-slate-400 gap-2 animate-pulse">
            <p className="text-lg">🧭 Reading through the codebase and history...</p>
            <p className="text-sm">This can take up to a minute for larger repositories.</p>
          </div>
        )}

        {!loading && !hasGenerated && !error && (
          <div className="flex items-center justify-center h-full text-slate-400 text-center px-8">
            Generate a grounded onboarding guide covering entry points, key modules, the data layer, and recent activity.
          </div>
        )}

        {!loading && guide && (
          <div className="prose prose-slate max-w-none">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{guide}</ReactMarkdown>
          </div>
        )}
      </div>
    </div>
  );
}