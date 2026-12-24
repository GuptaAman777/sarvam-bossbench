import { useCallback, useEffect, useState } from "react";
import { Dices, Sparkles, Trash2, Zap } from "lucide-react";
import { api, CHAOS_TYPES, LANGUAGES, PRO_EMOTION_TAGS, PRO_SOUND_TAGS, PRO_SPEAKERS } from "./api/client";
import { ArenaSplitView } from "./components/ArenaSplitView";
import { BossSidebar } from "./components/BossSidebar";
import { BugLoggerModal, type BugDraft } from "./components/BugLoggerModal";
import { BurstHeatmap } from "./components/BurstHeatmap";
import { DriftLoopChart } from "./components/DriftLoopChart";
import { ExportFeedbackModal } from "./components/ExportFeedbackModal";
import { HeaderHUD } from "./components/HeaderHUD";
import { LangSweepView } from "./components/LangSweepView";
import { SettingsModal } from "./components/SettingsModal";
import type {
  ActiveView,
  BattleRunResponse,
  BossDefinition,
  BugTicket,
  BurstRunResponse,
  DriftRunResponse,
  HealthResponse,
  LangSweepResponse,
  SideResult,
} from "./types";

export default function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [bosses, setBosses] = useState<BossDefinition[]>([]);
  const [bugs, setBugs] = useState<BugTicket[]>([]);
  const [maxChars, setMaxChars] = useState(500);

  const [activeView, setActiveView] = useState<ActiveView>("boss_1_codemix");
  const [activeTier, setActiveTier] = useState<1 | 2 | 3>(1);
  const [driftCaseId, setDriftCaseId] = useState("b4_t1");

  const [promptText, setPromptText] = useState("");
  const [sandboxText, setSandboxText] = useState("<happy>You came back! [LAUGH] I knew you would.</happy>");
  const [sandboxLang, setSandboxLang] = useState("hi-IN");
  const [sandboxSpeaker, setSandboxSpeaker] = useState("aparna_en_companion");
  const [sandboxPace, setSandboxPace] = useState(1.0);
  const [sandboxPitch, setSandboxPitch] = useState(0.0);
  const [sandboxLoudness, setSandboxLoudness] = useState(1.0);
  const [sandboxSampleRate, setSandboxSampleRate] = useState(22050);
  const [sandboxStream, setSandboxStream] = useState(false);

  const [chaosType, setChaosType] = useState<(typeof CHAOS_TYPES)[number]["id"]>("random");
  const [chaosModel, setChaosModel] = useState<string>("sarvam-105b-conversations");
  const [chaosHint, setChaosHint] = useState("");
  const [generating, setGenerating] = useState(false);

  const [battlesByKey, setBattlesByKey] = useState<Record<string, BattleRunResponse>>({});
  const [drift, setDrift] = useState<DriftRunResponse | null>(null);
  const [burst, setBurst] = useState<BurstRunResponse | null>(null);
  const [langSweep, setLangSweep] = useState<LangSweepResponse | null>(null);
  const [sweepRunning, setSweepRunning] = useState<string | null>(null);
  const [sweepRunningAll, setSweepRunningAll] = useState(false);
  const [sweepAiDrafting, setSweepAiDrafting] = useState<string | null>(null);
  const [sweepClearing, setSweepClearing] = useState<string | null>(null);
  const [sweepGeneratingPrompts, setSweepGeneratingPrompts] = useState(false);
  const [sweepApplyingPreset, setSweepApplyingPreset] = useState(false);
  const [sweepSttMode, setSweepSttMode] = useState<"verbatim" | "transcribe" | "codemix">("verbatim");
  const [clearingBattleAudio, setClearingBattleAudio] = useState(false);

  const [running, setRunning] = useState(false);
  const [triaging, setTriaging] = useState(false);
  const [showExportModal, setShowExportModal] = useState(false);
  const [showSettingsModal, setShowSettingsModal] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [bugDraft, setBugDraft] = useState<BugDraft | null>(null);
  const [bugFilter, setBugFilter] = useState<string>("ALL");

  const refreshMeta = useCallback(async () => {
    try {
      const [h, b, bg] = await Promise.all([api.getHealth(), api.getBosses(), api.getBugs()]);
      setHealth(h);
      setBosses(b.bosses);
      setMaxChars(b.beta_max_chars || 500);
      setBugs(bg.bugs);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Backend unreachable on :8000");
    }
  }, []);

  useEffect(() => {
    refreshMeta();
    api.getSettings().then((s) => {
      if (s.sarvam_llm_model) setChaosModel(s.sarvam_llm_model);
    }).catch(() => {});
    api.getLatestBurst().then((res) => {
      if (res.burst) setBurst(res.burst);
    }).catch(() => {});
    api.getLangSweep().then((res) => setLangSweep(res)).catch(() => {});
  }, [refreshMeta]);

  const currentBoss = bosses.find((b) => b.id === activeView) ?? null;
  const currentCase = currentBoss?.cases.find((c) => c.chaos_tier === activeTier) ?? currentBoss?.cases[0] ?? null;

  const handleSelectTier = (tier: 1 | 2 | 3) => {
    setActiveTier(tier);
    setDriftCaseId(`b4_t${tier}`);
  };

  useEffect(() => {
    if (activeView === "sandbox") {
      setPromptText(sandboxText);
      return;
    }
    if (activeView === "boss_4_drift") {
      const targetId = `b4_t${activeTier}`;
      if (driftCaseId !== targetId) setDriftCaseId(targetId);
      api.getLatestDrift(targetId).then((res) => {
        setDrift(res.session);
      }).catch(() => {});
      return;
    }
    if (currentCase) {
      setPromptText(currentCase.text);
      // Always re-check latest cached run dynamically so cleared cache stays empty across tab switches
      const key = `${activeView}_t${activeTier}`;
      api.getLatestBattle(activeView, currentCase.id).then((res) => {
        setBattlesByKey((prev) => {
          const next = { ...prev };
          if (res.run) {
            next[key] = res.run;
          } else {
            delete next[key];
          }
          return next;
        });
      }).catch(() => {});
    }
  }, [activeView, activeTier, currentCase?.id, driftCaseId]); // eslint-disable-line react-hooks/exhaustive-deps

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3200);
  };

  const battleKey = activeView === "sandbox" ? "sandbox" : `${activeView}_t${activeTier}`;
  const activeBattle = battlesByKey[battleKey] ?? null;

  const handleRunBattle = async (forceRefresh = false, textOverride?: string) => {
    const textToUse = textOverride ?? promptText;
    setError(null);
    setRunning(true);
    try {
      const isEdited =
        textOverride !== undefined ||
        activeView === "sandbox" ||
        (currentCase ? textToUse !== currentCase.text : true);
      const res = await api.runBattle({
        boss_id: activeView === "sandbox" ? "sandbox" : activeView,
        case_id: activeView === "sandbox" ? "sandbox_custom" : currentCase?.id || "custom",
        chaos_tier: activeTier,
        custom_text: isEdited ? textToUse : undefined,
        invariants: isEdited ? undefined : currentCase?.invariants,
        language_code: activeView === "sandbox" ? sandboxLang : currentCase?.language_code,
        beta_params:
          activeView === "sandbox"
            ? {
                speaker: sandboxSpeaker,
                pace: sandboxPace,
                pitch: sandboxPitch,
                loudness: sandboxLoudness,
                speech_sample_rate: sandboxSampleRate,
                use_stream: sandboxStream,
              }
            : undefined,
        force_refresh: forceRefresh,
      });
      setBattlesByKey((prev) => ({ ...prev, [battleKey]: res }));
      await refreshMeta();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Battle failed");
    } finally {
      setRunning(false);
    }
  };

  const handleGeneratePrompt = async (
    autoRun = false,
    overrideType?: (typeof CHAOS_TYPES)[number]["id"],
    overrideHint?: string
  ) => {
    setError(null);
    setGenerating(true);
    try {
      const mappedType =
        overrideType ??
        (activeView === "boss_1_codemix"
          ? "code_mix"
          : activeView === "boss_2_numbers"
          ? "numbers_codes"
          : activeView === "boss_3_expressive"
          ? "expressive_tags"
          : activeView === "boss_5_boundary"
          ? "adversarial_weird"
          : chaosType);
      const res = await api.generatePrompt({
        chaos_type: mappedType,
        language_code: activeView === "sandbox" ? sandboxLang : currentCase?.language_code || "hi-IN",
        chaos_tier: activeView === "sandbox" ? undefined : activeTier,
        boss_name: activeView === "sandbox" ? "Custom Sandbox" : `${currentBoss?.name ?? activeView} (${currentCase?.label ?? ""})`,
        custom_hint: overrideHint !== undefined ? overrideHint : activeView === "sandbox" ? chaosHint : "",
        model: chaosModel,
        max_chars: 320,
      });
      setPromptText(res.text);
      if (activeView === "sandbox") setSandboxText(res.text);
      await refreshMeta();
      showToast(`Generated ${res.effective_preset} (${res.char_count} chars · ${res.latency_ms}ms)`);
      if (autoRun) {
        await handleRunBattle(false, res.text);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "105B generation failed");
    } finally {
      setGenerating(false);
    }
  };

  const handleVote = async (vote: "beta" | "baseline" | "tie" | "both_fail") => {
    if (!activeBattle) return;
    try {
      await api.voteBattle(activeBattle.id, vote);
      setBattlesByKey((prev) => ({
        ...prev,
        [battleKey]: { ...activeBattle, blind_human_vote: vote },
      }));
      showToast(`Vote recorded: ${vote.replace("_", " ").toUpperCase()}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Vote failed");
    }
  };

  const handleSaveBattleComment = async (comment: string) => {
    if (!activeBattle) return;
    const res = await api.saveBattleComment(activeBattle.id, comment);
    setBattlesByKey((prev) => ({
      ...prev,
      [battleKey]: { ...activeBattle, user_comment: res.user_comment },
    }));
    showToast("Battle note saved to SQLite.");
  };

  const handleClearBattleAudio = async () => {
    if (!activeBattle) return;
    setClearingBattleAudio(true);
    setError(null);
    try {
      const res = await api.clearBattleAudio(activeBattle.id);
      setBattlesByKey((prev) => {
        const next = { ...prev };
        delete next[battleKey];
        return next;
      });
      await refreshMeta();
      showToast(res.message);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to clear audio");
    } finally {
      setClearingBattleAudio(false);
    }
  };

  const handleRunDrift = async (customText?: string) => {
    setError(null);
    setRunning(true);
    try {
      const res = await api.runDrift({
        case_id: driftCaseId,
        text: customText,
        hops: 4,
        compare_baseline: true,
      });
      setDrift(res);
      await refreshMeta();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Drift loop failed");
    } finally {
      setRunning(false);
    }
  };

  const handleDriftFeedback = async (body: { human_vote?: "beta" | "baseline" | "tie" | "both_fail"; user_comment?: string }) => {
    if (!drift?.id) return;
    const res = await api.saveDriftFeedback(drift.id, body);
    setDrift((prev) => (prev ? { ...prev, human_vote: (res.human_vote as DriftRunResponse["human_vote"]) ?? prev.human_vote, user_comment: res.user_comment } : prev));
    showToast(body.human_vote ? `Drift vote saved: ${body.human_vote.replace("_", " ").toUpperCase()}` : "Drift note saved to SQLite.");
  };

  const openDriftBugLogger = () => {
    if (!drift) return;
    const bFirst = drift.beta.hops[0];
    const bLast = drift.beta.hops[drift.beta.hops.length - 1];
    setBugDraft({
      battle_run_id: null,
      severity: "P2",
      category: "Telephone Drift Loop",
      title: `${drift.beta.model}: Drift observation on ${drift.case_id}`,
      summary: `CER ${bFirst ? (bFirst.cer * 100).toFixed(1) : "?"}% -> ${bLast ? (bLast.cer * 100).toFixed(1) : "?"}%, Duration ${bFirst?.duration_sec.toFixed(2) ?? "?"}s -> ${bLast?.duration_sec.toFixed(2) ?? "?"}s. ${drift.user_comment || ""}`,
      repro_curl: `# Run POST /api/drift/run with {"case_id": "${drift.case_id}", "hops": 4} using $SARVAM_API_KEY`,
      expected_behavior: drift.start_text,
      actual_behavior: `Hop ${bLast?.hop ?? "?"}: "${bLast?.transcript || ""}"`,
      audio_path: bLast?.audio_path || null,
      dsp_snapshot: { case_id: drift.case_id, beta_hops: drift.beta.hops.length },
    });
  };

  const handleRunLangSweep = async (languageCode?: string) => {
    setError(null);
    if (languageCode) {
      setSweepRunning(languageCode);
      try {
        const res = await api.runLangSweep({ language_codes: [languageCode], stt_mode: sweepSttMode });
        setLangSweep(res);
        await refreshMeta();
        const errCount = res.errors?.length ?? 0;
        showToast(
          errCount > 0
            ? `${languageCode} error: ${res.errors![0].error}`
            : `Completed ${languageCode}!`
        );
      } catch (e) {
        setError(e instanceof Error ? e.message : "Language sweep failed");
      } finally {
        setSweepRunning(null);
      }
      return;
    }

    // Run sequentially per language so EACH row animates live & updates progress bar immediately!
    const codes = langSweep?.languages.map((l) => l.language_code) ?? [];
    if (!codes.length) return;
    setSweepRunningAll(true);
    let doneCount = 0;
    try {
      for (const code of codes) {
        setSweepRunning(code);
        const res = await api.runLangSweep({ language_codes: [code], stt_mode: sweepSttMode });
        setLangSweep(res);
        doneCount += 1;
        await refreshMeta();
        if (res.errors && res.errors.length > 0) {
          showToast(`${code} returned an error — continuing sweep`);
        }
      }
      showToast(`11-Language Sweep complete (${doneCount}/${codes.length})!`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Language sweep stopped");
    } finally {
      setSweepRunning(null);
      setSweepRunningAll(false);
    }
  };

  const handleSaveLangComment = async (languageCode: string, comment: string) => {
    await api.saveLangSweepComment(languageCode, comment);
    const updated = await api.getLangSweep();
    setLangSweep(updated);
    showToast(`Saved ${languageCode} note.`);
  };

  const handleClearLangAudio = async (languageCode: string) => {
    setSweepClearing(languageCode);
    setError(null);
    try {
      const res = await api.clearLangSweepAudio(languageCode);
      setLangSweep(res);
      await refreshMeta();
      showToast(res.message);
    } catch (e) {
      setError(e instanceof Error ? e.message : `Failed to clear ${languageCode} audio`);
    } finally {
      setSweepClearing(null);
    }
  };

  const handleAiLogLangError = async (languageCode: string) => {
    setSweepAiDrafting(languageCode);
    setError(null);
    try {
      const res = await api.aiDraftLangSweepBug(languageCode, chaosModel);
      setBugDraft(res.bug_draft);
      await refreshMeta();
      showToast(`Sarvam AI drafted ${res.bug_draft.severity} ticket for ${languageCode} (${res.model} · ${res.latency_ms}ms)`);
    } catch (e) {
      setError(e instanceof Error ? e.message : `AI error drafting failed for ${languageCode}`);
    } finally {
      setSweepAiDrafting(null);
    }
  };

  const handleSelectLangPreset = async (presetId: string) => {
    setSweepApplyingPreset(true);
    setError(null);
    try {
      const res = await api.applyLangSweepPreset(presetId);
      setLangSweep(res);
      showToast(`Applied preset "${presetId}" across all 11 languages. Click RUN or RUN ALL 11 to test.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to apply preset");
    } finally {
      setSweepApplyingPreset(false);
    }
  };

  const handleGenerateLangPrompts = async (customHint: string) => {
    setSweepGeneratingPrompts(true);
    setError(null);
    try {
      const res = await api.generateLangSweepPrompts({ custom_hint: customHint, model: chaosModel });
      setLangSweep(res);
      await refreshMeta();
      showToast(
        `Generated ${res.generated_count ?? 11} prompts (${res.model ?? chaosModel} · ${res.latency_ms ?? 0}ms) — theme: "${res.theme ?? "random"}"`
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to generate 11-language prompts");
    } finally {
      setSweepGeneratingPrompts(false);
    }
  };

  const handleRunBurst = async (opts: { model_target: "beta" | "baseline"; concurrency: number; text: string; use_stream: boolean }) => {
    setError(null);
    setRunning(true);
    try {
      const res = await api.runBurst(opts);
      setBurst(res);
      await refreshMeta();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Burst run failed");
    } finally {
      setRunning(false);
    }
  };

  const handleSaveBurstComment = async (comment: string) => {
    if (!burst?.id) return;
    const res = await api.saveBurstComment(burst.id, comment);
    setBurst((prev) => (prev ? { ...prev, user_comment: res.user_comment } : prev));
    showToast("Burst note saved to SQLite.");
  };

  const openBugLogger = (side: SideResult) => {
    const flags = side.verdict.anomaly_flags;
    const sev = side.verdict.severity || "P2";
    setBugDraft({
      battle_run_id: activeBattle?.id ?? null,
      severity: sev,
      category: flags.some((f) => f.includes("ENTITY"))
        ? "Digit / Entity Drop"
        : flags.some((f) => f.includes("CUTOFF"))
        ? "Tail Truncation"
        : flags.some((f) => f.includes("CLIP"))
        ? "Digital Clipping"
        : flags.some((f) => f.includes("TAG"))
        ? "Control Tag Leak"
        : "Pronunciation / Text Eval",
      title: `${side.model}: ${flags[0] || "Quality issue"} on ${activeBattle?.case_id || "sandbox"}`,
      summary: `WER ${(side.text_eval.wer * 100).toFixed(1)}%, Entity survival ${Math.round(side.text_eval.entity_survival_rate * 100)}%, TTFA ${side.dsp.ttfa_ms}ms.`,
      repro_curl: side.repro_curl,
      expected_behavior: activeBattle?.input_text || promptText,
      actual_behavior: `Transcript: "${side.stt.transcript}" | Flags: ${flags.join(", ") || "none"}`,
      audio_path: side.audio_path,
      dsp_snapshot: { ...side.dsp, waveform_peaks: undefined },
    });
  };

  const handleSaveBug = async (draft: BugDraft) => {
    await api.createBug(draft);
    await refreshMeta();
    showToast("Bug ticket saved to SQLite dossier.");
  };

  const handleDeleteBug = async (id: string) => {
    await api.deleteBug(id);
    await refreshMeta();
    showToast(`Deleted ${id}`);
  };

  const handleTriageNotes = async () => {
    setTriaging(true);
    setError(null);
    try {
      const res = await api.triageNotesToBugs();
      await refreshMeta();
      showToast(`${res.message} (${res.latency_ms}ms)`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "AI triage failed");
    } finally {
      setTriaging(false);
    }
  };

  const handleGenerateExport = async (opts: {
    ai_model:
      | "sarvam-105b"
      | "sarvam-105b-conversations"
      | "deepseekv4.1-flash-1214"
      | "deepseekv4.1-flash-1017-interactive"
      | "deepseekv4-pro"
      | "none";
    output_filename: "FEEDBACK.md" | "FEEDBACK_EXPORT.md";
  }) => {
    const res = await api.exportFeedback(opts);
    await refreshMeta();
    showToast(`Saved ${opts.output_filename} (${res.report_writer || opts.ai_model})`);
    return res;
  };

  const insertTag = (tag: string) => setPromptText((prev) => `${prev}${prev.endsWith(" ") || !prev ? "" : " "}${tag} `);
  const filteredBugs = bugFilter === "ALL" ? bugs : bugs.filter((b) => b.severity === bugFilter);

  const aiBtnLabel = `AI: ${chaosModel}`;

  const sandboxControls = (
    <div className="flex flex-col gap-3 rounded-md border border-arcade-border bg-arcade-deep p-3 font-mono text-xs">
      {/* AI Chaos Generator (Sarvam-105B) */}
      <div className="flex flex-col gap-2 rounded-md border border-emerald-500/40 bg-emerald-950/20 p-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold text-emerald-300">
            <Dices className="h-3.5 w-3.5" />
            AI CHAOS GENERATOR ({chaosModel}) · POST /v2/chat/completions
          </span>
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              disabled={generating || running}
              onClick={() => handleGeneratePrompt(false, chaosType)}
              className="inline-flex items-center gap-1 rounded border border-emerald-400/70 bg-emerald-500/20 px-2.5 py-1 text-[10px] font-bold text-emerald-200 hover:bg-emerald-500/30 disabled:opacity-50"
            >
              <Dices className="h-3 w-3" />
              {generating ? "GENERATING..." : "GENERATE"}
            </button>
            <button
              type="button"
              disabled={generating || running}
              onClick={() => handleGeneratePrompt(true, chaosType)}
              className="inline-flex items-center gap-1 rounded bg-emerald-400 px-2.5 py-1 text-[10px] font-bold text-slate-950 hover:bg-emerald-300 disabled:opacity-50"
            >
              <Zap className="h-3 w-3" />
              GEN + RUN BATTLE
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-4">
          <select
            value={chaosType}
            onChange={(e) => setChaosType(e.target.value as (typeof CHAOS_TYPES)[number]["id"])}
            className="rounded border border-arcade-border bg-arcade-card px-2 py-1 text-[11px] text-white"
          >
            {CHAOS_TYPES.map((ct) => (
              <option key={ct.id} value={ct.id}>{ct.label}</option>
            ))}
          </select>
          <select
            value={chaosModel}
            onChange={(e) => setChaosModel(e.target.value)}
            className="rounded border border-arcade-border bg-arcade-card px-2 py-1 text-[11px] text-white"
          >
            <option value="sarvam-105b-conversations">sarvam-105b-conversations (fast)</option>
            <option value="deepseekv4.1-flash-1214">DeepSeek V4.1 Flash 1214 (GA)</option>
            <option value="deepseekv4.1-flash-1017-interactive">DeepSeek V4.1 Flash Interactive</option>
            <option value="deepseekv4-pro">DeepSeek V4 Pro (beta)</option>
            <option value="sarvam-105b">sarvam-105b (reasoning)</option>
          </select>
          <input
            value={chaosHint}
            onChange={(e) => setChaosHint(e.target.value)}
            placeholder="Optional hint: e.g. python traceback + tamil, scary train story..."
            className="sm:col-span-2 rounded border border-arcade-border bg-arcade-card px-2.5 py-1 text-[11px] text-white placeholder:text-slate-500"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        <span className="text-[10px] text-slate-400">EMOTION TAGS:</span>
        {PRO_EMOTION_TAGS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => insertTag(t)}
            className="rounded border border-arcade-orange/40 bg-arcade-orange/10 px-1.5 py-0.5 text-[10px] text-orange-200 hover:bg-arcade-orange/25"
          >
            {t}
          </button>
        ))}
        <span className="ml-2 text-[10px] text-slate-400">SOUNDS:</span>
        {PRO_SOUND_TAGS.map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => insertTag(t)}
            className="rounded border border-arcade-cyan/40 bg-arcade-cyan/10 px-1.5 py-0.5 text-[10px] text-sky-200 hover:bg-arcade-cyan/25"
          >
            {t}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3 lg:grid-cols-6">
        <label className="flex flex-col gap-1">
          <span className="text-[10px] text-slate-400">LANGUAGE</span>
          <select
            value={sandboxLang}
            onChange={(e) => setSandboxLang(e.target.value)}
            className="rounded border border-arcade-border bg-arcade-card px-2 py-1 text-white"
          >
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>{l.label}</option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1 sm:col-span-2">
          <span className="text-[10px] text-slate-400">SPEAKER (PRO COMPATIBLE)</span>
          <select
            value={sandboxSpeaker}
            onChange={(e) => setSandboxSpeaker(e.target.value)}
            className="rounded border border-arcade-border bg-arcade-card px-2 py-1 text-white"
          >
            {PRO_SPEAKERS.map((sp) => (
              <option key={sp} value={sp}>{sp}</option>
            ))}
          </select>
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-[10px] text-slate-400">PACE ({sandboxPace.toFixed(1)})</span>
          <input type="range" min={0.5} max={2.0} step={0.1} value={sandboxPace} onChange={(e) => setSandboxPace(Number(e.target.value))} />
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-[10px] text-slate-400">PITCH ({sandboxPitch.toFixed(2)})</span>
          <input type="range" min={-0.5} max={0.5} step={0.05} value={sandboxPitch} onChange={(e) => setSandboxPitch(Number(e.target.value))} />
        </label>

        <label className="flex flex-col gap-1">
          <span className="text-[10px] text-slate-400">LOUDNESS ({sandboxLoudness.toFixed(1)})</span>
          <input type="range" min={0.1} max={2.5} step={0.1} value={sandboxLoudness} onChange={(e) => setSandboxLoudness(Number(e.target.value))} />
        </label>
      </div>

      <div className="flex flex-wrap items-center gap-4">
        <label className="flex items-center gap-2 text-[11px] text-slate-300">
          Sample Rate:
          <select
            value={sandboxSampleRate}
            onChange={(e) => setSandboxSampleRate(Number(e.target.value))}
            className="rounded border border-arcade-border bg-arcade-card px-2 py-0.5 text-white"
          >
            {[8000, 16000, 22050, 24000, 44100, 48000].map((sr) => (
              <option key={sr} value={sr}>{sr} Hz</option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2 text-[11px] text-slate-300">
          <input type="checkbox" checked={sandboxStream} onChange={(e) => setSandboxStream(e.target.checked)} />
          Use HTTP Stream (<code>/text-to-speech/stream</code>)
        </label>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-arcade-bg scanline-subtle">
      <HeaderHUD
        health={health}
        exporting={false}
        onExport={() => setShowExportModal(true)}
        onOpenBugs={() => setActiveView("bugs")}
        onOpenSettings={() => setShowSettingsModal(true)}
      />

      <main className="mx-auto flex max-w-[1600px] flex-col gap-4 p-4 lg:flex-row">
        <BossSidebar
          bosses={bosses}
          activeView={activeView}
          activeTier={activeTier}
          bugsCount={bugs.length}
          langSweepDone={langSweep?.languages.filter((l) => l.result !== null).length ?? 0}
          onSelectView={setActiveView}
          onSelectTier={handleSelectTier}
        />

        <section className="min-w-0 flex-1">
          {error && (
            <div className="mb-3 rounded-md border border-red-500/60 bg-red-950/50 px-3 py-2 font-mono text-xs text-red-200">
              {error}
            </div>
          )}
          {toast && (
            <div className="mb-3 rounded-md border border-emerald-500/50 bg-emerald-950/40 px-3 py-2 font-mono text-xs text-emerald-200">
              {toast}
            </div>
          )}

          <div>
          {activeView === "lang_sweep" ? (
            <LangSweepView
              data={langSweep}
              runningCode={sweepRunning}
              runningAll={sweepRunningAll}
              aiDraftingCode={sweepAiDrafting}
              clearingCode={sweepClearing}
              generatingPrompts={sweepGeneratingPrompts}
              applyingPreset={sweepApplyingPreset}
              sttMode={sweepSttMode}
              onSttModeChange={setSweepSttMode}
              aiLabel={aiBtnLabel}
              onRunAll={() => handleRunLangSweep()}
              onRunOne={(code) => handleRunLangSweep(code)}
              onSaveComment={handleSaveLangComment}
              onClearAudio={handleClearLangAudio}
              onAiLogError={handleAiLogLangError}
              onSelectPreset={handleSelectLangPreset}
              onGeneratePrompts={handleGenerateLangPrompts}
            />
          ) : activeView === "boss_4_drift" ? (
            <DriftLoopChart
              cases={bosses.find((b) => b.id === "boss_4_drift")?.cases ?? []}
              activeCaseId={driftCaseId}
              onSelectCase={(cid) => {
                setDriftCaseId(cid);
                const m = cid.match(/b4_t([123])/);
                if (m) setActiveTier(Number(m[1]) as 1 | 2 | 3);
              }}
              running={running}
              drift={drift}
              onRunDrift={handleRunDrift}
              onFeedback={handleDriftFeedback}
              onLogDriftBug={openDriftBugLogger}
            />
          ) : activeView === "bugs" ? (
            <div className="flex flex-col gap-3 rounded-lg border border-arcade-border bg-arcade-card p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-pixel text-xs text-amber-300">BUG DOSSIER ({filteredBugs.length})</h2>
                <div className="flex flex-wrap items-center gap-2 font-mono text-xs">
                  <button
                    type="button"
                    onClick={handleTriageNotes}
                    disabled={triaging}
                    className="inline-flex items-center gap-1.5 rounded border border-emerald-400/70 bg-emerald-500/15 px-3 py-1 font-bold text-emerald-300 hover:bg-emerald-500/25 disabled:opacity-50"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    {triaging ? "TRIAGING..." : "AI TRIAGE NOTES → BUGS"}
                  </button>
                  <div className="flex gap-1">
                    {["ALL", "P0", "P1", "P2", "P3"].map((sev) => (
                      <button
                        key={sev}
                        type="button"
                        onClick={() => setBugFilter(sev)}
                        className={`rounded px-2.5 py-1 ${
                          bugFilter === sev ? "bg-amber-400 font-bold text-slate-950" : "bg-arcade-deep text-slate-300"
                        }`}
                      >
                        {sev}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {filteredBugs.length === 0 ? (
                <p className="py-8 text-center font-mono text-xs text-slate-500">
                  No tickets logged for filter {bugFilter}. Run a Battle and click LOG BUG on any failure.
                </p>
              ) : (
                <div className="flex flex-col gap-2.5">
                  {filteredBugs.map((bug) => (
                    <div key={bug.id} className="rounded-md border border-arcade-border bg-arcade-deep p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className={`rounded px-2 py-0.5 font-mono text-[10px] font-bold ${
                            bug.severity === "P0" || bug.severity === "P1"
                              ? "bg-red-500/20 text-red-300"
                              : "bg-amber-500/20 text-amber-300"
                          }`}>
                            {bug.severity}
                          </span>
                          <span className="text-xs font-bold text-white">{bug.title}</span>
                          <span className="font-mono text-[10px] text-slate-500">{bug.id}</span>
                        </div>
                        <button
                          type="button"
                          onClick={() => handleDeleteBug(bug.id)}
                          className="text-slate-500 hover:text-red-400"
                          title="Delete ticket"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                      <p className="mt-1.5 text-xs text-slate-300">{bug.summary}</p>
                      <pre className="mt-2 max-h-36 overflow-auto rounded border border-arcade-border bg-arcade-bg p-2 font-mono text-[10px] text-emerald-300">
                        {bug.repro_curl}
                      </pre>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="flex flex-col gap-4">
              <ArenaSplitView
                title={
                  activeView === "sandbox"
                    ? "CUSTOM SANDBOX"
                    : `${currentBoss?.name ?? "Boss Arena"} — ${currentCase?.label ?? ""}`
                }
                subtitle={
                  activeView === "sandbox"
                    ? "Free-text experimentation with verified bulbul:v4-pro tags, speakers, pace, pitch, loudness & HTTP streaming."
                    : currentCase?.notes || currentBoss?.subtitle || ""
                }
                promptText={promptText}
                onPromptChange={(val) => {
                  setPromptText(val);
                  if (activeView === "sandbox") setSandboxText(val);
                }}
                chaosTier={activeTier}
                onTierChange={setActiveTier}
                showTierSelector={activeView !== "sandbox"}
                invariants={activeView === "sandbox" ? undefined : currentCase?.invariants}
                maxChars={maxChars}
                running={running}
                generating={generating}
                clearingAudio={clearingBattleAudio}
                aiLabel={aiBtnLabel}
                battle={activeBattle}
                onRunBattle={handleRunBattle}
                onQuickGenerate={
                  activeView === "sandbox"
                    ? undefined
                    : (hint) => handleGeneratePrompt(false, undefined, hint)
                }
                onClearAudio={handleClearBattleAudio}
                onVote={handleVote}
                onSaveComment={handleSaveBattleComment}
                onLogBug={openBugLogger}
                extraControls={activeView === "sandbox" ? sandboxControls : undefined}
              />

              {activeView === "boss_5_boundary" && (
                <BurstHeatmap
                  running={running}
                  burst={burst}
                  onRunBurst={handleRunBurst}
                  onSaveComment={handleSaveBurstComment}
                />
              )}
            </div>
          )}
          </div>
        </section>
      </main>

      {bugDraft && (
        <BugLoggerModal
          draft={bugDraft}
          onClose={() => setBugDraft(null)}
          onSave={handleSaveBug}
        />
      )}

      {showExportModal && (
        <ExportFeedbackModal
          onClose={() => setShowExportModal(false)}
          onGenerate={handleGenerateExport}
        />
      )}

      {showSettingsModal && (
        <SettingsModal
          onClose={() => setShowSettingsModal(false)}
          onChanged={async (msg, clearedScope) => {
            if (clearedScope) {
              setBattlesByKey({});
              setDrift(null);
              api.getLangSweep().then((res) => setLangSweep(res)).catch(() => {});
            }
            api.getSettings().then((s) => {
              if (s.sarvam_llm_model) setChaosModel(s.sarvam_llm_model);
            }).catch(() => {});
            await refreshMeta();
            showToast(msg);
          }}
        />
      )}
    </div>
  );
}
