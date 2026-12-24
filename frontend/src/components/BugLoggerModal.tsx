import { useState } from "react";
import { X } from "lucide-react";

export interface BugDraft {
  battle_run_id: string | null;
  severity: "P0" | "P1" | "P2" | "P3";
  category: string;
  title: string;
  summary: string;
  repro_curl: string;
  expected_behavior: string;
  actual_behavior: string;
  audio_path: string | null;
  dsp_snapshot: Record<string, unknown> | null;
}

interface Props {
  draft: BugDraft;
  onClose: () => void;
  onSave: (bug: BugDraft) => Promise<void>;
}

export function BugLoggerModal({ draft, onClose, onSave }: Props) {
  const [form, setForm] = useState<BugDraft>(draft);
  const [saving, setSaving] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      await onSave(form);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <form
        onSubmit={submit}
        className="modal-enter flex max-h-[90vh] w-full max-w-2xl flex-col gap-3 overflow-auto rounded-lg border border-arcade-orange/60 bg-arcade-card p-5"
      >
        <div className="flex items-center justify-between">
          <h3 className="font-pixel text-xs text-arcade-orange">LOG BUG TICKET</h3>
          <button type="button" onClick={onClose} className="text-slate-400 hover:text-white">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 font-mono text-xs">
          <select
            value={form.severity}
            onChange={(e) => setForm({ ...form, severity: e.target.value as BugDraft["severity"] })}
            className="rounded border border-arcade-border bg-arcade-deep px-2.5 py-2 text-white"
          >
            <option value="P0">P0 — Blocker / Empty / 5xx</option>
            <option value="P1">P1 — Cutoff / Entity Drop / Tag Leak</option>
            <option value="P2">P2 — Clipping / Pronunciation</option>
            <option value="P3">P3 — Latency / Minor Polish</option>
          </select>

          <input
            value={form.category}
            onChange={(e) => setForm({ ...form, category: e.target.value })}
            className="sm:col-span-2 rounded border border-arcade-border bg-arcade-deep px-2.5 py-2 text-white"
            placeholder="Category"
          />
        </div>

        <input
          required
          value={form.title}
          onChange={(e) => setForm({ ...form, title: e.target.value })}
          className="rounded border border-arcade-border bg-arcade-deep px-3 py-2 text-xs text-white"
          placeholder="Concise bug title"
        />

        <textarea
          rows={2}
          value={form.summary}
          onChange={(e) => setForm({ ...form, summary: e.target.value })}
          className="rounded border border-arcade-border bg-arcade-deep px-3 py-2 text-xs text-white"
          placeholder="Summary / impact"
        />

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          <textarea
            rows={2}
            value={form.expected_behavior}
            onChange={(e) => setForm({ ...form, expected_behavior: e.target.value })}
            className="rounded border border-arcade-border bg-arcade-deep px-3 py-2 text-xs text-white"
            placeholder="Expected behavior"
          />
          <textarea
            rows={2}
            value={form.actual_behavior}
            onChange={(e) => setForm({ ...form, actual_behavior: e.target.value })}
            className="rounded border border-arcade-border bg-arcade-deep px-3 py-2 text-xs text-white"
            placeholder="Actual behavior"
          />
        </div>

        <textarea
          rows={5}
          value={form.repro_curl}
          onChange={(e) => setForm({ ...form, repro_curl: e.target.value })}
          className="rounded border border-arcade-border bg-arcade-bg px-3 py-2 font-mono text-[11px] text-emerald-300"
          placeholder="Sanitized curl command ($SARVAM_API_KEY)"
        />

        <div className="flex justify-end gap-2 pt-1 font-mono text-xs">
          <button
            type="button"
            onClick={onClose}
            className="rounded border border-arcade-border px-3 py-1.5 text-slate-300 hover:text-white"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="rounded bg-arcade-orange px-4 py-1.5 font-bold text-slate-950 hover:bg-orange-400 disabled:opacity-50"
          >
            {saving ? "SAVING..." : "SAVE TICKET"}
          </button>
        </div>
      </form>
    </div>
  );
}
