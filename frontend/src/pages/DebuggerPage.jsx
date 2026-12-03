import { useState } from "react";
import { FlaskConical, Gauge, GitCompare, Workflow } from "lucide-react";
import { CodeEditorPane } from "../components/debugger/CodeEditorPane";
import { AnalysisPane } from "../components/debugger/AnalysisPane";
import { CodeDiffViewer } from "../components/debugger/CodeDiffViewer";
import { TestResultsPanel } from "../components/debugger/TestResultsPanel";
import { OptimizationPanel } from "../components/debugger/OptimizationPanel";
import { AgentTraceBar } from "../components/debugger/AgentTraceBar";
import { StatusBadge } from "../components/common/StatusBadge";

const RESULT_TABS = [
  { id: "diff", label: "Code Comparison", icon: GitCompare },
  { id: "tests", label: "Test Results & Output", icon: FlaskConical },
  { id: "optimize", label: "Optimization", icon: Gauge },
  { id: "agents", label: "Agent Trace", icon: Workflow },
];

export function DebuggerPage({
  code,
  onChangeCode,
  filename,
  onChangeFilename,
  beginnerMode,
  onToggleBeginnerMode,
  runTests,
  onToggleRunTests,
  resolvedTheme,
  loading,
  rerunningTests,
  error,
  debugResult,
  staticResult,
  onRunDebug,
  onRunStaticAnalyze,
  onRerunSandboxTests,
}) {
  const [activeTab, setActiveTab] = useState("diff");
  const [copiedKey, setCopiedKey] = useState(null);

  const handleCopy = async (text, key) => {
    try {
      await navigator.clipboard.writeText(text || "");
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1600);
    } catch {
      // Clipboard API fallback ignored
    }
  };

  const bugs = debugResult?.detected_bugs || staticResult?.bugs || [];
  const correctedCode = debugResult?.corrected_code || "";
  const testResults = debugResult?.test_results || null;

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight">Python Multi-Agent Debugger</h1>
          <p className="text-xs cp-text-muted">
            Split-screen editor, deterministic AST &amp; AI inspection, side-by-side diff, and isolated sandbox testing.
          </p>
        </div>
        {debugResult && (
          <div className="flex items-center gap-2 text-xs">
            <span className="cp-text-muted">Workflow Status:</span>
            <StatusBadge status={debugResult.status} />
            <span className="cp-card-muted px-2 py-0.5 font-mono">
              Attempts: {debugResult.attempts_used}/{debugResult.max_attempts}
            </span>
          </div>
        )}
      </div>

      {error && (
        <div className="p-3.5 rounded-lg border border-rose-500/30 bg-rose-500/10 text-xs text-rose-300">
          {error}
        </div>
      )}

      {/* Split-Screen Workbench */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-stretch">
        <CodeEditorPane
          code={code}
          onChangeCode={onChangeCode}
          filename={filename}
          onChangeFilename={onChangeFilename}
          resolvedTheme={resolvedTheme}
          beginnerMode={beginnerMode}
          onToggleBeginnerMode={onToggleBeginnerMode}
          runTests={runTests}
          onToggleRunTests={onToggleRunTests}
          onDebug={onRunDebug}
          onAnalyzeOnly={onRunStaticAnalyze}
          loading={loading}
          correctedCode={correctedCode}
          copied={copiedKey}
          onCopyCode={handleCopy}
        />

        <AnalysisPane
          bugs={bugs}
          explanations={debugResult?.explanations}
          beginnerMode={beginnerMode}
          onToggleBeginnerMode={onToggleBeginnerMode}
          verification={debugResult?.verification}
          loading={loading}
        />
      </div>

      {/* Bottom Results Section */}
      {debugResult && (
        <section className="cp-card overflow-hidden">
          <div className="px-4 pt-3 border-b cp-border flex flex-wrap items-center gap-1">
            {RESULT_TABS.map(({ id, label, icon: Icon }) => {
              const isActive = activeTab === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => setActiveTab(id)}
                  className={`px-3.5 py-2 text-xs font-medium rounded-t-lg border-b-2 flex items-center gap-1.5 cursor-pointer transition-colors ${
                    isActive
                      ? "border-indigo-500 text-indigo-400 bg-indigo-500/10"
                      : "border-transparent cp-text-muted hover:text-indigo-300"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{label}</span>
                </button>
              );
            })}
          </div>

          <div className="p-4">
            {activeTab === "diff" && (
              <CodeDiffViewer
                originalCode={debugResult.original_code}
                correctedCode={debugResult.corrected_code}
                filename={filename}
                resolvedTheme={resolvedTheme}
                copied={copiedKey}
                onCopyCode={handleCopy}
              />
            )}

            {activeTab === "tests" && (
              <TestResultsPanel
                testResults={testResults}
                onRerunTests={onRerunSandboxTests}
                rerunning={rerunningTests}
              />
            )}

            {activeTab === "optimize" && (
              <OptimizationPanel optimizationReport={debugResult.optimization_report} />
            )}

            {activeTab === "agents" && (
              <AgentTraceBar
                agentTrace={debugResult.agent_trace}
                attemptsUsed={debugResult.attempts_used}
                maxAttempts={debugResult.max_attempts}
                verification={debugResult.verification}
              />
            )}
          </div>
        </section>
      )}
    </div>
  );
}
