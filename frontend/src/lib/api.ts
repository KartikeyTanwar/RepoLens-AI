const API_BASE_URL = "http://localhost:8000/api";

export interface Repository {
  id: number;
  github_url: string;
  owner: string;
  name: string;
  branch: string | null;
  commit_sha: string | null;
  indexing_status: string;
  created_at: string;
}

export async function ingestRepository(githubUrl: string) {
  const response = await fetch(`${API_BASE_URL}/repositories/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ github_url: githubUrl }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to ingest repository");
  }
  return response.json();
}

export async function listRepositories(): Promise<Repository[]> {
  const response = await fetch(`${API_BASE_URL}/repositories/`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to load repositories");
  }
  return response.json();
}

export async function getRepository(repoId: number): Promise<Repository> {
  const response = await fetch(`${API_BASE_URL}/repositories/${repoId}`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to load repository");
  }
  return response.json();
}

export async function deleteRepository(repoId: number) {
  const response = await fetch(`${API_BASE_URL}/repositories/${repoId}`, {
    method: "DELETE",
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to delete repository");
  }
  return response.json();
}

export async function chatWithAgent(repoId: number, message: string) {
  const response = await fetch(`${API_BASE_URL}/agent/${repoId}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message }),
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Agent chat failed");
  }
  return response.json();
}

export async function getArchitectureGraph(repoId: number) {
  const response = await fetch(`${API_BASE_URL}/architecture/${repoId}/graph`);

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to load architecture graph");
  }
  return response.json();
}

export async function generateOnboardingGuide(repoId: number) {
  const response = await fetch(`${API_BASE_URL}/onboarding/${repoId}/guide`, {
    method: "POST",
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || "Failed to generate onboarding guide");
  }
  return response.json();
}