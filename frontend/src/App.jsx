import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { AppLayout } from "./components/layout/AppLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { DebuggerPage } from "./pages/DebuggerPage";
import { HistoryPage } from "./pages/HistoryPage";
import { DocsPage } from "./pages/DocsPage";
import { SettingsPage } from "./pages/SettingsPage";
import { useTheme } from "./hooks/useTheme";
import { SAMPLE_SNIPPETS } from "./data/sampleSnippets";
import {
  deleteSessionById,
  extractApiError,
  fetchHealth,
  fetchSessionById,
  fetchSessions,
  runDebugWorkflow,
  runSandboxTest,
  runStaticAnalyze,
} from "./services/api";

function WorkspaceShell() {
  const navigate = useNavigate();
  const { theme, resolvedTheme, systemScheme, setTheme, cycleTheme } = useTheme();

  const [health, setHealth] = useState(null);
  const [sessionsData, setSessionsData] = useState(null);
  const [sessionsLoading, setSessionsLoading] = useState(false);
  const [sessionsError, setSessionsError] = useState("");

  // Active Debugger state
  const [code, setCode] = useState(SAMPLE_SNIPPETS[0].code);
  const [filename, setFilename] = useState(SAMPLE_SNIPPETS[0].filename);
  const [beginnerMode, setBeginnerMode] = useState(() => {
    try {
      return localStorage.getItem("codepilot-beginner-mode") === "true";
    } catch {
      return false;
    }
  });
  const [runTests, setRunTests] = useState(true);
  const [debugLoading, setDebugLoading] = useState(false);
  const [rerunningTests, setRerunningTests] = useState(false);
  const [debugError, setDebugError] = useState("");
  const [debugResult, setDebugResult] = useState(null);
  const [staticResult, setStaticResult] = useState(null);

  const loadHealth = useCallback(async () => {
    try {
      const data = await fetchHealth();
      setHealth(data);
    } catch {
      setHealth(null);
    }
  }, []);

  const loadSessions = useCallback(async () => {
    setSessionsLoading(true);
    setSessionsError("");
    try {
      const data = await fetchSessions();
      setSessionsData(data);
    } catch (err) {
      setSessionsError(extractApiError(err));
    } finally {
      setSessionsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHealth();
    loadSessions();
  }, [loadHealth, loadSessions]);

  const handleToggleDefaultBeginnerMode = (val) => {
    setBeginnerMode(val);
    try {
      localStorage.setItem("codepilot-beginner-mode", String(val));
    } catch {
      // Ignore storage errors
    }
  };

  const handleRunDebug = async () => {
    setDebugLoading(true);
    setDebugError("");
    try {
      const result = await runDebugWorkflow({
        code,
        beginnerMode,
        runTests,
        filename,
      });
      setDebugResult(result);
      setStaticResult(null);
      loadSessions();
    } catch (err) {
      setDebugError(extractApiError(err));
    } finally {
      setDebugLoading(false);
    }
  };

  const handleRunStaticAnalyze = async () => {
    setDebugLoading(true);
    setDebugError("");
    try {
      const res = await runStaticAnalyze(code);
      setStaticResult(res);
    } catch (err) {
      setDebugError(extractApiError(err));
    } finally {
      setDebugLoading(false);
    }
  };

  const handleRerunSandboxTests = async () => {
    if (!debugResult) return;
    setRerunningTests(true);
    setDebugError("");
    try {
      const updatedReport = await runSandboxTest({
        code: debugResult.corrected_code || code,
        testCode: debugResult.test_results?.generated_test_code,
      });
      setDebugResult((prev) => (prev ? { ...prev, test_results: updatedReport } : prev));
    } catch (err) {
      setDebugError(extractApiError(err));
    } finally {
      setRerunningTests(false);
    }
  };

  const handleOpenSession = async (sessionId) => {
    setDebugLoading(true);
    setDebugError("");
    try {
      const detail = await fetchSessionById(sessionId);
      const expl = detail.explanations || {};
      setCode(detail.original_code);
      setFilename(`session_${sessionId.slice(0, 6)}.py`);
      setDebugResult({
        session_id: detail.session_id,
        status: detail.status,
        original_code: detail.original_code,
        corrected_code: detail.corrected_code,
        unified_diff: expl.unified_diff || "",
        detected_bugs: detail.detected_bugs || [],
        explanations: expl,
        test_results: detail.test_results || {},
        optimization_report: detail.optimization_report || {},
        verification: expl.verification || null,
        attempts_used: expl.attempts_used || 1,
        max_attempts: expl.max_attempts || 3,
        agent_trace: expl.agent_trace || [],
        created_at: detail.created_at,
      });
      navigate("/debugger");
    } catch (err) {
      setSessionsError(extractApiError(err));
    } finally {
      setDebugLoading(false);
    }
  };

  const handleDeleteSession = async (sessionId) => {
    try {
      await deleteSessionById(sessionId);
      if (debugResult?.session_id === sessionId) {
        setDebugResult(null);
      }
      loadSessions();
    } catch (err) {
      setSessionsError(extractApiError(err));
    }
  };

  return (
    <AppLayout
      currentSessionId={debugResult?.session_id}
      theme={theme}
      resolvedTheme={resolvedTheme}
      onCycleTheme={cycleTheme}
      health={health}
    >
      <Routes>
        <Route
          path="/"
          element={
            <DashboardPage
              sessionsData={sessionsData}
              loading={sessionsLoading}
              error={sessionsError}
              onRefresh={loadSessions}
              onOpenSession={handleOpenSession}
            />
          }
        />
        <Route
          path="/debugger"
          element={
            <DebuggerPage
              code={code}
              onChangeCode={setCode}
              filename={filename}
              onChangeFilename={setFilename}
              beginnerMode={beginnerMode}
              onToggleBeginnerMode={setBeginnerMode}
              runTests={runTests}
              onToggleRunTests={setRunTests}
              resolvedTheme={resolvedTheme}
              loading={debugLoading}
              rerunningTests={rerunningTests}
              error={debugError}
              debugResult={debugResult}
              staticResult={staticResult}
              onRunDebug={handleRunDebug}
              onRunStaticAnalyze={handleRunStaticAnalyze}
              onRerunSandboxTests={handleRerunSandboxTests}
            />
          }
        />
        <Route
          path="/history"
          element={
            <HistoryPage
              sessionsData={sessionsData}
              loading={sessionsLoading}
              error={sessionsError}
              onOpenSession={handleOpenSession}
              onDeleteSession={handleDeleteSession}
            />
          }
        />
        <Route path="/docs" element={<DocsPage />} />
        <Route
          path="/settings"
          element={
            <SettingsPage
              theme={theme}
              systemScheme={systemScheme}
              onSetTheme={setTheme}
              defaultBeginnerMode={beginnerMode}
              onToggleDefaultBeginnerMode={handleToggleDefaultBeginnerMode}
              health={health}
              onRefreshHealth={loadHealth}
            />
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <WorkspaceShell />
    </BrowserRouter>
  );
}
