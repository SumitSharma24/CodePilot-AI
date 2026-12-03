import { useRef } from "react";
import Editor from "@monaco-editor/react";
import {
  Check,
  Copy,
  Download,
  Eraser,
  Play,
  Sparkles,
  Upload,
  Wand2,
} from "lucide-react";
import { SAMPLE_SNIPPETS } from "../../data/sampleSnippets";

export function CodeEditorPane({
  code,
  onChangeCode,
  filename,
  onChangeFilename,
  resolvedTheme,
  beginnerMode,
  onToggleBeginnerMode,
  runTests,
  onToggleRunTests,
  onDebug,
  onAnalyzeOnly,
  loading,
  correctedCode,
  copied,
  onCopyCode,
}) {
  const fileInputRef = useRef(null);

  const handleFileUpload = (event) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!file.name.endsWith(".py")) {
      alert("Please select a valid Python (.py) file.");
      event.target.value = "";
      return;
    }
    const reader = new FileReader();
    reader.onload = (e) => {
      onChangeCode(String(e.target?.result || ""));
      onChangeFilename(file.name);
    };
    reader.readAsText(file);
    event.target.value = "";
  };

  const handleFormat = () => {
    const formatted = code
      .replace(/\r\n/g, "\n")
      .split("\n")
      .map((line) => line.replace(/[ \t]+$/g, ""))
      .join("\n")
      .trimEnd()
      .concat("\n");
    onChangeCode(formatted);
  };

  const handleDownloadCorrected = () => {
    const target = correctedCode || code;
    const blob = new Blob([target], { type: "text/x-python;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `fixed_${filename || "submission.py"}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <section className="cp-card flex flex-col overflow-hidden">
      <div className="p-3 border-b cp-border flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-indigo-400">
            Python Editor
          </span>
          <span className="px-2 py-0.5 text-[11px] rounded cp-card-muted font-mono">
            {filename || "submission.py"}
          </span>
          <span className="px-2 py-0.5 text-[11px] rounded bg-blue-500/10 text-blue-400 border border-blue-500/25">
            Python 3.11+
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <select
            aria-label="Load sample Python snippet"
            defaultValue=""
            onChange={(e) => {
              const snippet = SAMPLE_SNIPPETS.find((s) => s.id === e.target.value);
              if (snippet) {
                onChangeCode(snippet.code);
                onChangeFilename(snippet.filename);
              }
            }}
            className="cp-btn-secondary text-xs rounded-lg px-2.5 py-1.5 cursor-pointer"
          >
            <option value="" disabled>
              Load Sample...
            </option>
            {SAMPLE_SNIPPETS.map((s) => (
              <option key={s.id} value={s.id}>
                {s.label}
              </option>
            ))}
          </select>

          <input
            ref={fileInputRef}
            type="file"
            accept=".py"
            className="hidden"
            onChange={handleFileUpload}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="cp-btn-secondary px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1.5 cursor-pointer"
            title="Upload .py file"
          >
            <Upload className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Upload .py</span>
          </button>

          <button
            type="button"
            onClick={handleFormat}
            className="cp-btn-secondary px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1 cursor-pointer"
            title="Clean trailing whitespace and line endings"
          >
            <Wand2 className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">Format</span>
          </button>

          <button
            type="button"
            onClick={() => onCopyCode(code, "original")}
            className="cp-btn-secondary px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1 cursor-pointer"
            title="Copy source code"
          >
            {copied === "original" ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          </button>

          <button
            type="button"
            onClick={() => onChangeCode("")}
            className="cp-btn-secondary px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1 cursor-pointer"
            title="Clear editor"
          >
            <Eraser className="w-3.5 h-3.5" />
          </button>

          {correctedCode && (
            <button
              type="button"
              onClick={handleDownloadCorrected}
              className="cp-btn-secondary px-2.5 py-1.5 rounded-lg text-xs flex items-center gap-1.5 cursor-pointer"
              title="Download corrected Python code"
            >
              <Download className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Download Fix</span>
            </button>
          )}
        </div>
      </div>

      <div className="h-[380px] lg:h-[430px] w-full">
        <Editor
          height="100%"
          defaultLanguage="python"
          language="python"
          theme={resolvedTheme === "dark" ? "vs-dark" : "light"}
          value={code}
          onChange={(val) => onChangeCode(val ?? "")}
          options={{
            minimap: { enabled: false },
            fontSize: 13.5,
            lineNumbers: "on",
            scrollBeyondLastLine: false,
            automaticLayout: true,
            tabSize: 4,
            wordWrap: "on",
            padding: { top: 12 },
          }}
        />
      </div>

      <div className="p-3 border-t cp-border flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="inline-flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={beginnerMode}
              onChange={(e) => onToggleBeginnerMode(e.target.checked)}
              className="rounded accent-indigo-500"
            />
            <span className="font-medium">Explain Like I&apos;m a Beginner</span>
          </label>

          <label className="inline-flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={runTests}
              onChange={(e) => onToggleRunTests(e.target.checked)}
              className="rounded accent-indigo-500"
            />
            <span className="cp-text-muted">Run Sandbox Tests</span>
          </label>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={loading || !code.trim()}
            onClick={onAnalyzeOnly}
            className="cp-btn-secondary px-3 py-2 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Static Scan</span>
          </button>

          <button
            type="button"
            disabled={loading || !code.trim()}
            onClick={onDebug}
            className="cp-btn-primary px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-2 cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" />
            <span>{loading ? "Running Agents..." : "Debug Code"}</span>
          </button>
        </div>
      </div>
    </section>
  );
}
