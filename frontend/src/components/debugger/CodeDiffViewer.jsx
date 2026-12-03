import { DiffEditor } from "@monaco-editor/react";
import { Check, Copy, Download, GitCompare } from "lucide-react";

export function CodeDiffViewer({
  originalCode,
  correctedCode,
  filename,
  resolvedTheme,
  copied,
  onCopyCode,
}) {
  const handleDownload = () => {
    const blob = new Blob([correctedCode || originalCode], { type: "text/x-python;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `fixed_${filename || "submission.py"}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs cp-text-muted">
          <GitCompare className="w-4 h-4 text-indigo-400" />
          <span>Left: Original Submitted Code · Right: AI/Static Corrected Code</span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onCopyCode(correctedCode, "corrected")}
            className="cp-btn-secondary px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
          >
            {copied === "corrected" ? (
              <Check className="w-3.5 h-3.5 text-emerald-400" />
            ) : (
              <Copy className="w-3.5 h-3.5" />
            )}
            <span>Copy Corrected Code</span>
          </button>
          <button
            type="button"
            onClick={handleDownload}
            className="cp-btn-primary px-3 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1.5 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Download .py</span>
          </button>
        </div>
      </div>

      <div className="h-[340px] border cp-border rounded-lg overflow-hidden">
        <DiffEditor
          height="100%"
          language="python"
          theme={resolvedTheme === "dark" ? "vs-dark" : "light"}
          original={originalCode || ""}
          modified={correctedCode || originalCode || ""}
          options={{
            readOnly: true,
            renderSideBySide: true,
            minimap: { enabled: false },
            fontSize: 13,
            scrollBeyondLastLine: false,
            automaticLayout: true,
          }}
        />
      </div>
    </div>
  );
}
