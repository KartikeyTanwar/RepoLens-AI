"use client";

import { Repository } from "@/lib/api";

interface RepositoryExplorerProps {
  repos: Repository[];
  selectedRepoId: number | null;
  onSelect: (repo: Repository) => void;
  onDelete: (repo: Repository) => void;
  deletingId: number | null;
  loading: boolean;
  error: string;
  onRefresh: () => void;
}

const STATUS_STYLES: Record<string, string> = {
  ready: "bg-green-100 text-green-700 border-green-200",
  indexing: "bg-amber-100 text-amber-700 border-amber-200",
  pending: "bg-amber-100 text-amber-700 border-amber-200",
  failed: "bg-red-100 text-red-700 border-red-200",
};

function StatusBadge({ status }: { status: string }) {
  const style = STATUS_STYLES[status] || "bg-slate-100 text-slate-600 border-slate-200";
  const isBusy = status === "indexing" || status === "pending";
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium border ${style}`}
    >
      {isBusy && <span className="w-1.5 h-1.5 rounded-full bg-current animate-pulse" />}
      {status}
    </span>
  );
}

export default function RepositoryExplorer({
  repos,
  selectedRepoId,
  onSelect,
  onDelete,
  deletingId,
  loading,
  error,
  onRefresh,
}: RepositoryExplorerProps) {
  return (
    <div className="bg-white rounded-xl shadow-sm border border-slate-200 flex flex-col h-full overflow-hidden">
      <div className="p-4 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-800">Repositories</h2>
          <p className="text-sm text-slate-500">
            {repos.length} indexed
          </p>
        </div>
        <button
          onClick={onRefresh}
          disabled={loading}
          className="text-sm px-3 py-1.5 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 disabled:opacity-50 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500"
        >
          {loading ? "Refreshing..." : "Refresh"}
        </button>
      </div>

      {error && (
        <p className="m-4 text-sm text-red-600 bg-red-50 p-3 rounded-lg border border-red-200">
          {error}
        </p>
      )}

      <div className="flex-1 overflow-y-auto divide-y divide-slate-100">
        {repos.length === 0 && !loading ? (
          <div className="p-6 text-center text-slate-400 text-sm">
            No repositories yet. Analyze one above to get started.
          </div>
        ) : (
          repos.map((repo) => {
            const isSelected = repo.id === selectedRepoId;
            const isDeleting = deletingId === repo.id;
            return (
              <div
                key={repo.id}
                onClick={() => onSelect(repo)}
                className={`p-4 cursor-pointer transition-colors ${
                  isSelected ? "bg-blue-50" : "hover:bg-slate-50"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-800 truncate">
                      {repo.owner}/{repo.name}
                    </p>
                    <p className="text-xs text-slate-400 mt-0.5">
                      {new Date(repo.created_at).toLocaleString()}
                    </p>
                  </div>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      onDelete(repo);
                    }}
                    disabled={isDeleting}
                    className="text-xs text-slate-400 hover:text-red-600 disabled:opacity-50 shrink-0 transition-colors focus:outline-none focus:ring-2 focus:ring-red-400 rounded"
                    aria-label={`Delete ${repo.owner}/${repo.name}`}
                  >
                    {isDeleting ? "Deleting..." : "Delete"}
                  </button>
                </div>
                <div className="mt-2">
                  <StatusBadge status={repo.indexing_status} />
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}