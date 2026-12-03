import axios from "axios";

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || "").trim().replace(/\/+$/, "");

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 90000,
  headers: {
    "Content-Type": "application/json",
  },
});

export function extractApiError(error) {
  if (error.response?.data?.detail) {
    return String(error.response.data.detail);
  }
  if (error.code === "ECONNABORTED") {
    return "Request timed out while waiting for the debugging workflow.";
  }
  if (!error.response) {
    return "Cannot reach the backend server. Verify the backend service is running and VITE_API_BASE_URL is configured.";
  }
  return `Request failed with status ${error.response.status}.`;
}

export async function fetchHealth() {
  const { data } = await apiClient.get("/api/health");
  return data;
}

export async function runStaticAnalyze(code) {
  const { data } = await apiClient.post("/api/analyze", { code });
  return data;
}

export async function runDebugWorkflow({ code, beginnerMode, runTests, filename }) {
  const { data } = await apiClient.post("/api/debug", {
    code,
    beginner_mode: beginnerMode,
    run_tests: runTests,
    filename,
  });
  return data;
}

export async function runSandboxTest({ code, testCode }) {
  const { data } = await apiClient.post("/api/test", {
    code,
    test_code: testCode || null,
  });
  return data;
}

export async function fetchSessions(limit = 50) {
  const { data } = await apiClient.get(`/api/sessions?limit=${limit}`);
  return data;
}

export async function fetchSessionById(sessionId) {
  const { data } = await apiClient.get(`/api/sessions/${encodeURIComponent(sessionId)}`);
  return data;
}

export async function deleteSessionById(sessionId) {
  const { data } = await apiClient.delete(`/api/sessions/${encodeURIComponent(sessionId)}`);
  return data;
}

export async function saveSessionTestResults(sessionId, report) {
  const { data } = await apiClient.post(
    `/api/sessions/${encodeURIComponent(sessionId)}/test-results`,
    report
  );
  return data;
}
