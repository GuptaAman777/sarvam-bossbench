import { useState } from "react";
import { Download, FileText, Printer, Sparkles, X } from "lucide-react";
import type { ExportFeedbackResponse } from "../types";

type ReportModel =
  | "sarvam-105b-conversations"
  | "sarvam-105b"
  | "deepseekv4.1-flash-1214"
  | "deepseekv4.1-flash-1017-interactive"
  | "deepseekv4-pro"
  | "none";

interface Props {
  onClose: () => void;
  onGenerate: (opts: {
    ai_model: ReportModel;
    output_filename: "FEEDBACK.md" | "FEEDBACK_EXPORT.md";
  }) => Promise<ExportFeedbackResponse>;
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderInline(text: string): string {
  return escapeHtml(text)
    .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function markdownToExecutiveHtml(md: string): string {
  const lines = md.split(/\r?\n/);
  const out: string[] = [];
  let inCode = false;
  let codeLang = "";
  let codeBuf: string[] = [];
  let inUl = false;
  let inOl = false;
  let inTable = false;
  let tableHeaderDone = false;
  let inTicketCard = false;

  const closeLists = () => {
    if (inUl) {
      out.push("</ul>");
      inUl = false;
    }
    if (inOl) {
      out.push("</ol>");
      inOl = false;
    }
  };

  const closeTable = () => {
    if (inTable) {
      out.push("</tbody></table></div>");
      inTable = false;
      tableHeaderDone = false;
    }
  };

  const closeTicket = () => {
    if (inTicketCard) {
      out.push("</div>");
      inTicketCard = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (trimmed.startsWith("```")) {
      if (!inCode) {
        closeLists();
        closeTable();
        inCode = true;
        codeLang = trimmed.slice(3).trim();
        codeBuf = [];
      } else {
        out.push(
          `<div class="code-wrap">${codeLang ? `<div class="code-lang">${escapeHtml(codeLang)}</div>` : ""}<pre><code>${escapeHtml(
            codeBuf.join("\n")
          )}</code></pre></div>`
        );
        inCode = false;
        codeLang = "";
      }
      continue;
    }

    if (inCode) {
      codeBuf.push(raw);
      continue;
    }

    if (!trimmed) {
      closeLists();
      closeTable();
      continue;
    }

    if (trimmed === "---") {
      closeLists();
      closeTable();
      closeTicket();
      out.push('<hr class="divider" />');
      continue;
    }

    // Markdown table
    if (trimmed.startsWith("|") && trimmed.endsWith("|")) {
      closeLists();
      const cells = trimmed
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      if (cells.every((c) => /^:?-{2,}:?$/.test(c))) {
        continue;
      }
      if (!inTable) {
        inTable = true;
        tableHeaderDone = false;
        out.push('<div class="table-wrap"><table><thead><tr>');
        for (const c of cells) {
          out.push(`<th>${renderInline(c)}</th>`);
        }
        out.push("</tr></thead><tbody>");
        tableHeaderDone = true;
      } else if (tableHeaderDone) {
        out.push("<tr>");
        cells.forEach((c, idx) => {
          out.push(`<td class="${idx > 0 ? "num" : "label"}">${renderInline(c)}</td>`);
        });
        out.push("</tr>");
      }
      continue;
    } else {
      closeTable();
    }

    if (raw.startsWith("# ")) {
      closeLists();
      closeTicket();
      out.push(
        `<div class="hero"><div class="hero-kicker">SARVAM AI · BETA QA REPORT</div><h1>${renderInline(
          raw.slice(2).trim()
        )}</h1></div>`
      );
      continue;
    }

    if (raw.startsWith("## ")) {
      closeLists();
      closeTicket();
      out.push(`<h2>${renderInline(raw.slice(3).trim())}</h2>`);
      continue;
    }

    if (raw.startsWith("### ")) {
      closeLists();
      closeTicket();
      const heading = raw.slice(4).trim();
      const sevMatch = heading.match(/^\[(P[0-3])\]\s*(.*)$/);
      if (sevMatch) {
        const sev = sevMatch[1];
        inTicketCard = true;
        out.push(
          `<div class="ticket ticket-${sev.toLowerCase()}"><div class="ticket-head"><span class="sev sev-${sev.toLowerCase()}">${sev}</span><span class="ticket-title">${renderInline(
            sevMatch[2]
          )}</span></div>`
        );
      } else {
        out.push(`<h3>${renderInline(heading)}</h3>`);
      }
      continue;
    }

    if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
      if (inOl) {
        out.push("</ol>");
        inOl = false;
      }
      if (!inUl) {
        out.push("<ul>");
        inUl = true;
      }
      out.push(`<li>${renderInline(trimmed.slice(2))}</li>`);
      continue;
    }

    const olMatch = trimmed.match(/^\d+\.\s+(.*)$/);
    if (olMatch) {
      if (inUl) {
        out.push("</ul>");
        inUl = false;
      }
      if (!inOl) {
        out.push("<ol>");
        inOl = true;
      }
      out.push(`<li>${renderInline(olMatch[1])}</li>`);
      continue;
    }

    closeLists();
    out.push(`<p>${renderInline(trimmed)}</p>`);
  }

  closeLists();
  closeTable();
  closeTicket();
  return out.join("\n");
}

function buildExecutiveDocument(md: string, title: string): string {
  const bodyHtml = markdownToExecutiveHtml(md);
  return `<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>${escapeHtml(title)}</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    @page { size: A4; margin: 14mm 14mm 16mm 14mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
    body {
      font-family: "Inter", system-ui, -apple-system, sans-serif;
      font-size: 10.5pt;
      line-height: 1.55;
      color: #0f172a;
      background: #f8fafc;
      margin: 0;
      padding: 24px;
    }
    .page {
      max-width: 820px;
      margin: 0 auto;
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 12px;
      padding: 34px 38px;
      box-shadow: 0 12px 32px -16px rgba(15, 23, 42, 0.18);
    }
    .print-bar {
      max-width: 820px;
      margin: 0 auto 14px auto;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 12px;
      color: #475569;
    }
    .print-btn {
      background: #ff6b2b;
      color: #0f172a;
      border: none;
      border-radius: 6px;
      padding: 8px 16px;
      font-weight: 700;
      cursor: pointer;
    }
    .hero {
      background: linear-gradient(135deg, #0b0d21 0%, #1b1f44 100%);
      color: #f8fafc;
      border-radius: 10px;
      padding: 22px 26px;
      margin-bottom: 18px;
      border-left: 5px solid #ff6b2b;
    }
    .hero-kicker {
      font-family: "JetBrains Mono", monospace;
      font-size: 8.5pt;
      letter-spacing: 0.12em;
      color: #ff9c6e;
      font-weight: 600;
      margin-bottom: 6px;
    }
    .hero h1 {
      font-size: 18pt;
      line-height: 1.25;
      margin: 0;
      font-weight: 800;
      letter-spacing: -0.02em;
    }
    h2 {
      font-size: 12.5pt;
      font-weight: 700;
      color: #0b0d21;
      margin: 22px 0 10px 0;
      padding-bottom: 5px;
      border-bottom: 2px solid #ff6b2b;
      break-after: avoid;
    }
    h3 {
      font-size: 10.5pt;
      font-weight: 700;
      color: #1e293b;
      margin: 14px 0 6px 0;
      break-after: avoid;
    }
    p { margin: 6px 0; color: #334155; }
    ul, ol { margin: 6px 0 10px 0; padding-left: 20px; color: #334155; }
    li { margin: 4px 0; }
    li strong { color: #0f172a; }
    hr.divider { border: none; border-top: 1px solid #e2e8f0; margin: 16px 0; }
    .inline-code {
      font-family: "JetBrains Mono", monospace;
      font-size: 8.6pt;
      background: #f1f5f9;
      border: 1px solid #e2e8f0;
      color: #0f172a;
      padding: 1px 5px;
      border-radius: 4px;
    }
    .table-wrap {
      margin: 10px 0 14px 0;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      overflow: hidden;
      break-inside: avoid;
    }
    table { width: 100%; border-collapse: collapse; font-size: 9pt; }
    thead tr { background: #0b0d21; color: #f8fafc; }
    th { text-align: left; padding: 8px 10px; font-weight: 600; font-family: "JetBrains Mono", monospace; font-size: 8.2pt; }
    th:not(:first-child) { text-align: right; }
    tbody tr:nth-child(even) { background: #f8fafc; }
    td { padding: 7px 10px; border-top: 1px solid #e2e8f0; color: #1e293b; }
    td.label { font-weight: 500; }
    td.num { text-align: right; font-family: "JetBrains Mono", monospace; font-size: 8.5pt; }
    .ticket {
      border: 1px solid #cbd5e1;
      border-left: 4px solid #64748b;
      border-radius: 8px;
      padding: 12px 14px;
      margin: 11px 0;
      background: #fcfdff;
      break-inside: avoid;
    }
    .ticket-p0, .ticket-p1 { border-left-color: #dc2626; }
    .ticket-p2 { border-left-color: #d97706; }
    .ticket-p3 { border-left-color: #0284c7; }
    .ticket-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
    .ticket-title { font-weight: 700; color: #0f172a; font-size: 9.8pt; }
    .sev {
      font-family: "JetBrains Mono", monospace;
      font-size: 7.5pt;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 4px;
      color: #ffffff;
      flex-shrink: 0;
    }
    .sev-p0, .sev-p1 { background: #dc2626; }
    .sev-p2 { background: #d97706; }
    .sev-p3 { background: #0284c7; }
    .code-wrap {
      margin: 8px 0 2px 0;
      border-radius: 6px;
      overflow: hidden;
      background: #0b0d21;
      border: 1px solid #1e293b;
      break-inside: avoid;
    }
    .code-lang {
      font-family: "JetBrains Mono", monospace;
      font-size: 7pt;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #94a3b8;
      background: #151836;
      padding: 3px 10px;
      border-bottom: 1px solid #2a2f5e;
    }
    pre {
      margin: 0;
      padding: 10px 12px;
      overflow-x: auto;
      font-family: "JetBrains Mono", monospace;
      font-size: 7.6pt;
      line-height: 1.45;
      color: #e2e8f0;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .footer {
      margin-top: 24px;
      padding-top: 10px;
      border-top: 1px solid #e2e8f0;
      display: flex;
      justify-content: space-between;
      font-family: "JetBrains Mono", monospace;
      font-size: 7.5pt;
      color: #64748b;
    }
    @media print {
      body { background: #ffffff; padding: 0; }
      .print-bar { display: none !important; }
      .page { border: none; box-shadow: none; padding: 0; max-width: 100%; border-radius: 0; }
    }
  </style>
</head>
<body>
  <div class="print-bar">
    <span>Executive PDF Preview — enable <strong>Background graphics</strong> in Print dialog for best colors.</span>
    <button class="print-btn" onclick="window.print()">Print / Save as PDF</button>
  </div>
  <div class="page">
    ${bodyHtml}
    <div class="footer">
      <span>Generated by Sarvam BossBench</span>
      <span>Keys sanitized ($SARVAM_API_KEY)</span>
    </div>
  </div>
</body>
</html>`;
}

export function ExportFeedbackModal({ onClose, onGenerate }: Props) {
  const [aiModel, setAiModel] = useState<ReportModel>("deepseekv4.1-flash-1214");
  const [filename, setFilename] = useState<"FEEDBACK.md" | "FEEDBACK_EXPORT.md">("FEEDBACK_EXPORT.md");
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ExportFeedbackResponse | null>(null);

  const runExport = async () => {
    setGenerating(true);
    setError(null);
    try {
      const res = await onGenerate({ ai_model: aiModel, output_filename: filename });
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed");
    } finally {
      setGenerating(false);
    }
  };

  const downloadMd = () => {
    if (!result) return;
    const blob = new Blob([result.markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadHtml = () => {
    if (!result) return;
    const html = buildExecutiveDocument(result.markdown, filename.replace(/\.md$/i, ""));
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename.replace(/\.md$/i, ".html");
    a.click();
    URL.revokeObjectURL(url);
  };

  const printAsPdf = () => {
    if (!result) return;
    const html = buildExecutiveDocument(result.markdown, filename.replace(/\.md$/i, ""));
    const win = window.open("", "_blank", "width=1024,height=800");
    if (!win) return;
    win.document.open();
    win.document.write(html);
    win.document.close();
    win.focus();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="modal-enter flex max-h-[90vh] w-full max-w-3xl flex-col gap-3 overflow-auto rounded-lg border border-arcade-orange/60 bg-arcade-card p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-arcade-orange" />
            <h3 className="font-pixel text-xs text-white">AI-POLISHED REPORT EXPORTER</h3>
          </div>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="text-xs text-slate-300">
          Computes all scorecard metrics, vote tallies, and sanitized <code>$SARVAM_API_KEY</code> cURLs directly from SQLite, then uses your selected Sarvam AI model to write polished engineering prose in the exact <code>FEEDBACK.md</code> format. Export as Markdown, styled HTML, or a print-ready executive PDF.
        </p>

        <div className="grid grid-cols-1 gap-3 font-mono text-xs sm:grid-cols-2">
          <label className="flex flex-col gap-1">
            <span className="text-[10px] text-slate-400">SARVAM AI WRITER MODEL</span>
            <select
              value={aiModel}
              onChange={(e) => setAiModel(e.target.value as typeof aiModel)}
              className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-2 text-white"
            >
              <option value="deepseekv4.1-flash-1214">DeepSeek V4.1 Flash 1214 (GA · sharp prose)</option>
              <option value="deepseekv4.1-flash-1017-interactive">DeepSeek V4.1 Flash Interactive (200+ tok/s)</option>
              <option value="deepseekv4-pro">DeepSeek V4 Pro (beta · if provisioned)</option>
              <option value="sarvam-105b-conversations">sarvam-105b-conversations (fast · ~2.5s)</option>
              <option value="sarvam-105b">sarvam-105b (reasoning · slower)</option>
              <option value="none">Local template only (0 credits)</option>
            </select>
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[10px] text-slate-400">SAVE TARGET FILE</span>
            <select
              value={filename}
              onChange={(e) => setFilename(e.target.value as typeof filename)}
              className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-2 text-white"
            >
              <option value="FEEDBACK_EXPORT.md">FEEDBACK_EXPORT.md (safe copy)</option>
              <option value="FEEDBACK.md">FEEDBACK.md (overwrite main report)</option>
            </select>
          </label>
        </div>

        {error && (
          <div className="rounded border border-red-500/60 bg-red-950/50 px-3 py-2 font-mono text-xs text-red-200">
            {error}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1 font-mono text-xs">
          <button
            type="button"
            onClick={runExport}
            disabled={generating}
            className="inline-flex items-center gap-1.5 rounded bg-arcade-orange px-4 py-2 font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50 arcade-glow-orange"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {generating ? "WRITING REPORT WITH AI..." : `GENERATE ${filename}`}
          </button>

          {result && (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={downloadMd}
                className="inline-flex items-center gap-1.5 rounded border border-arcade-cyan/70 bg-arcade-cyan/15 px-3 py-2 font-bold text-arcade-cyan hover:bg-arcade-cyan/25"
              >
                <Download className="h-3.5 w-3.5" />
                .MD
              </button>
              <button
                type="button"
                onClick={downloadHtml}
                className="inline-flex items-center gap-1.5 rounded border border-purple-400/70 bg-purple-500/15 px-3 py-2 font-bold text-purple-200 hover:bg-purple-500/25"
              >
                <FileText className="h-3.5 w-3.5" />
                .HTML
              </button>
              <button
                type="button"
                onClick={printAsPdf}
                className="inline-flex items-center gap-1.5 rounded border border-emerald-400/70 bg-emerald-500/15 px-3 py-2 font-bold text-emerald-300 hover:bg-emerald-500/25"
              >
                <Printer className="h-3.5 w-3.5" />
                EXECUTIVE PDF
              </button>
            </div>
          )}
        </div>

        {result && (
          <div className="flex flex-col gap-2 pt-1">
            <div className="flex items-center justify-between font-mono text-[10px] text-emerald-300">
              <span className="inline-flex items-center gap-1.5">
                <FileText className="h-3.5 w-3.5" />
                Saved to {result.feedback_path}
              </span>
              <span>Writer: {result.report_writer || aiModel}</span>
            </div>
            <pre className="max-h-72 overflow-auto rounded-md border border-arcade-border bg-arcade-bg p-3 font-mono text-[11px] leading-relaxed text-slate-200">
              {result.markdown}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
