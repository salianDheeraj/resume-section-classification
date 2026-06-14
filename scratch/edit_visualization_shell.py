from pathlib import Path

file_path = Path("/home/dheeraj/resume-section-classification/frontend/components/visualization-shell.tsx")
content = file_path.read_text(encoding="utf-8")

# Normalize line endings to \n
content = content.replace("\r\n", "\n")

# 1. Replace JobStatusResponse
old_job = """type JobStatusResponse = {
  success: boolean;
  job_id: string;
  status: "pending" | "running" | "succeeded" | "failed" | "cancelled";
  document_id?: string | null;
  message: string;
  error?: string | null;
};"""

new_job = """type JobStatusResponse = {
  success: boolean;
  job_id: string;
  status: "pending" | "running" | "succeeded" | "failed" | "cancelled";
  document_id?: string | null;
  message: string;
  progress?: number;
  progress_message?: string | null;
  error?: string | null;
};"""

if old_job in content:
    content = content.replace(old_job, new_job)
    print("Replaced JobStatusResponse")

# 2. Replace BackendStatus
old_status = """type BackendStatus =
  | { phase: "idle" }
  | { phase: "uploading" }
  | { phase: "processing"; message: string }
  | { phase: "ready"; documentId: string }
  | { phase: "error"; message: string };"""

new_status = """type BackendStatus =
  | { phase: "idle" }
  | { phase: "uploading" }
  | { phase: "processing"; message: string; progress?: number; progressMessage?: string | null }
  | { phase: "ready"; documentId: string }
  | { phase: "error"; message: string };"""

if old_status in content:
    content = content.replace(old_status, new_status)
    print("Replaced BackendStatus")

# 3. Replace setBackendStatus in loop
old_loop = """        setBackendStatus({ phase: "processing", message: statusData.message });"""
new_loop = """        setBackendStatus({
          phase: "processing",
          message: statusData.message,
          progress: statusData.progress,
          progressMessage: statusData.progress_message,
        });"""

if old_loop in content:
    content = content.replace(old_loop, new_loop)
    print("Replaced setBackendStatus in loop")

# 4. Replace processing render block inside BackendStatusBadge
old_render = """  if (status.phase === "processing") {
    return (
      <span
        style={{
          fontSize: "11px",
          color: "var(--accent-text)",
          background: "var(--accent-dim)",
          border: "1px solid rgba(91,140,255,0.25)",
          borderRadius: "4px",
          padding: "3px 8px",
          flexShrink: 0,
        }}
      >
        {status.message || "Processing…"}
      </span>
    );
  }"""

new_render = """  if (status.phase === "processing") {
    const progress = status.progress ?? 0;
    const progressMessage = status.progressMessage || status.message || "Processing…";
    return (
      <div
        style={{
          display: "flex",
          flexDirection: "column",
          gap: "4px",
          width: "250px",
          padding: "6px 10px",
          background: "var(--bg-elevated)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "6px",
          flexShrink: 0,
        }}
      >
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            fontSize: "10px",
            color: "var(--text-secondary)",
            lineHeight: 1.2,
          }}
        >
          <span style={{ textOverflow: "ellipsis", overflow: "hidden", whiteSpace: "nowrap", maxWidth: "190px" }} title={progressMessage}>
            {progressMessage}
          </span>
          <span style={{ fontFamily: "var(--font-mono)", fontWeight: "bold" }}>
            {Math.round(progress)}%
          </span>
        </div>
        <div
          style={{
            height: "4px",
            width: "100%",
            background: "var(--border-default)",
            borderRadius: "2px",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              height: "100%",
              width: `${progress}%`,
              background: "linear-gradient(90deg, var(--accent-text) 0%, #a5b4fc 100%)",
              borderRadius: "2px",
              transition: "width 0.3s ease-out-in",
            }}
          />
        </div>
      </div>
    );
  }"""

if old_render in content:
    content = content.replace(old_render, new_render)
    print("Replaced BackendStatusBadge render")

file_path.write_text(content, encoding="utf-8")
print("Successfully updated visualization-shell.tsx")
