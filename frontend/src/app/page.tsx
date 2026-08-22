"use client";

import { useState, useEffect, useCallback } from "react";
import {
  ingestRepository,
  listRepositories,
  deleteRepository,
  Repository,
} from "@/lib/api";
import ChatInterface from "@/components/ChatInterface";
import ArchitectureVisualizer from "@/components/ArchitectureVisualizer";
import RepositoryExplorer from "@/components/RepositoryExplorer";
import OnboardingGuide from "@/components/OnboardingGuide";

export default function Home() {
  const [repoUrl, setRepoUrl] = useState("");

  const [repos, setRepos] = useState<Repository[]>([]);
  const [listLoading, setListLoading] = useState(false);
  const [listError, setListError] = useState("");

  const [selectedRepo, setSelectedRepo] = useState<Repository | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const [ingestLoading, setIngestLoading] = useState(false);
  const [ingestError, setIngestError] = useState("");

  const [activeTab, setActiveTab] = useState<"chat" | "architecture" | "onboarding">("chat");

  const fetchRepos = useCallback(async (): Promise<Repository[]> => {
    try {
      setListLoading(true);
      setListError("");
      const data = await listRepositories();
      setRepos(data);
      return data;
    } catch (err: any) {
      setListError(err.message);
      return [];
    } finally {
      setListLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchRepos();
  }, [fetchRepos]);

  const handleIngest = async () => {
    try {
      setIngestLoading(true);
      setIngestError("");
      const data = await ingestRepository(repoUrl);
      const updated = await fetchRepos();
      const newRepo = updated.find((r) => r.id === data.repository_id);
      if (newRepo) {
        setSelectedRepo(newRepo);
        setActiveTab("chat");
      }
      setRepoUrl("");
    } catch (err: any) {
      setIngestError(err.message);
    } finally {
      setIngestLoading(false);
    }
  };

  const handleSelect = (repo: Repository) => {
    setSelectedRepo(repo);
    setActiveTab("chat");
  };

  const handleDelete = async (repo: Repository) => {
    const confirmed = window.confirm(
      `Delete ${repo.owner}/${repo.name}? This removes it from the database and vector store and cannot be undone.`
    );
    if (!confirmed) return;

    try {
      setDeletingId(repo.id);
      await deleteRepository(repo.id);
      if (selectedRepo?.id === repo.id) {
        setSelectedRepo(null);
      }
      await fetchRepos();
    } catch (err: any) {
      setListError(err.message);
    } finally {
      setDeletingId(null);
    }
  };

  const repoReady = selectedRepo?.indexing_status === "ready";

  return (
    <main className="flex min-h-screen flex-col p-8 bg-slate-50 text-slate-900">
      <div className="max-w-6xl w-full mx-auto space-y-8">
        {/* Header Section */}
        <div className="text-center mt-4">
          <h1 className="text-4xl font-bold tracking-tight text-slate-900">
            RepoLens AI
          </h1>
        </div>

        {/* Repository Input */}
        <div className="flex gap-4 items-center bg-white p-4 rounded-xl shadow-sm border border-slate-200">
          <input
            type="text"
            className="flex-1 p-3 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
            placeholder="https://github.com/owner/repo"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleIngest()}
            disabled={ingestLoading}
          />
          <button
            onClick={handleIngest}
            disabled={ingestLoading || !repoUrl}
            className="px-6 py-3 bg-blue-600 text-white font-semibold rounded-lg hover:bg-blue-700 disabled:opacity-50 transition-colors"
          >
            {ingestLoading ? "Indexing..." : "Analyze Repo"}
          </button>
        </div>

        {ingestError && (
          <p className="text-red-600 bg-red-50 p-4 rounded-lg border border-red-200">
            {ingestError}
          </p>
        )}

        {/* Explorer + Workspace */}
        <div className="grid grid-cols-1 md:grid-cols-[280px_1fr] gap-6 items-start">
          <div className="h-[650px]">
            <RepositoryExplorer
              repos={repos}
              selectedRepoId={selectedRepo?.id ?? null}
              onSelect={handleSelect}
              onDelete={handleDelete}
              deletingId={deletingId}
              loading={listLoading}
              error={listError}
              onRefresh={fetchRepos}
            />
          </div>

          <div>
            {!selectedRepo ? (
              <div className="h-[650px] flex items-center justify-center bg-white rounded-xl shadow-sm border border-slate-200 text-slate-400 text-lg text-center px-8">
                Select a repository from the list, or analyze a new one above.
              </div>
            ) : !repoReady ? (
              <div className="h-[650px] flex flex-col items-center justify-center gap-2 bg-white rounded-xl shadow-sm border border-slate-200 text-slate-500 text-center px-8">
                <p className="text-lg font-medium text-slate-700">
                  {selectedRepo.owner}/{selectedRepo.name}
                </p>
                <p>
                  {selectedRepo.indexing_status === "failed"
                    ? "Indexing failed for this repository. Delete it and analyze it again."
                    : "This repository is still indexing. Refresh the list in a moment."}
                </p>
              </div>
            ) : (
              <div className="space-y-4">
                {/* Tab Navigation */}
                <div className="flex gap-2">
                  <button
                    onClick={() => setActiveTab("chat")}
                    className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                      activeTab === "chat"
                        ? "bg-slate-800 text-white"
                        : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-100"
                    }`}
                  >
                    💬 Agent Chat
                  </button>
                  <button
                    onClick={() => setActiveTab("architecture")}
                    className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                      activeTab === "architecture"
                        ? "bg-slate-800 text-white"
                        : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-100"
                    }`}
                  >
                    🏗️ Architecture Graph
                  </button>
                  <button
                    onClick={() => setActiveTab("onboarding")}
                    className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                      activeTab === "onboarding"
                        ? "bg-slate-800 text-white"
                        : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-100"
                    }`}
                  >
                    📘 Onboarding Guide
                  </button>
                </div>

                {/* Tab Content */}
                {activeTab === "chat" ? (
                  <ChatInterface repoId={selectedRepo.id} />
                ) : activeTab === "architecture" ? (
                  <ArchitectureVisualizer repoId={selectedRepo.id} />
                ) : (
                  <OnboardingGuide repoId={selectedRepo.id} />
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}