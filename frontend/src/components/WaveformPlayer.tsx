import { useEffect, useRef, useState } from "react";
import { Pause, Play } from "lucide-react";
import type { AnomalyMarker } from "../types";

interface Props {
  audioUrl: string | null;
  peaks: number[];
  anomalies: AnomalyMarker[];
  accentColor: string;
  compact?: boolean;
  label?: string;
}

export function WaveformPlayer({
  audioUrl,
  peaks,
  anomalies,
  accentColor,
  compact = false,
  label,
}: Props) {
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const [duration, setDuration] = useState(0);
  const [rate, setRate] = useState<1 | 1.25>(1);

  useEffect(() => {
    setPlaying(false);
    setProgress(0);
    setDuration(0);
  }, [audioUrl]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    // Background grid
    ctx.fillStyle = "#0b0d21";
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(42, 47, 94, 0.45)";
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, h / 2);
    ctx.lineTo(w, h / 2);
    ctx.stroke();

    // Anomaly overlay regions
    for (const marker of anomalies) {
      const x1 = Math.max(0, marker.start_ratio * w);
      const x2 = Math.min(w, Math.max(x1 + 3, marker.end_ratio * w));
      ctx.fillStyle =
        marker.kind === "dead_air"
          ? "rgba(245, 158, 11, 0.25)"
          : "rgba(239, 68, 68, 0.32)";
      ctx.fillRect(x1, 0, x2 - x1, h);
      ctx.fillStyle = marker.kind === "dead_air" ? "#f59e0b" : "#ef4444";
      ctx.fillRect(x1, 0, x2 - x1, 3);
    }

    // Draw bars
    const count = Math.max(peaks.length, 1);
    const step = w / count;
    const barW = Math.max(1.5, step - 1.2);
    const maxAmp = Math.max(0.05, ...peaks);

    for (let i = 0; i < count; i++) {
      const norm = Math.min(1, (peaks[i] ?? 0) / maxAmp);
      const barH = Math.max(2, norm * (h - 14));
      const x = i * step;
      const y = (h - barH) / 2;
      const played = i / count <= progress;
      ctx.fillStyle = played ? accentColor : "rgba(148, 163, 184, 0.35)";
      ctx.fillRect(x, y, barW, barH);
    }

    // Playhead
    const px = progress * w;
    ctx.strokeStyle = "#ffffff";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, h);
    ctx.stroke();
  }, [peaks, anomalies, progress, accentColor]);

  const togglePlay = () => {
    const el = audioRef.current;
    if (!el || !audioUrl) return;
    if (playing) {
      el.pause();
    } else {
      el.playbackRate = rate;
      el.play().catch(() => setPlaying(false));
    }
  };

  const handleSeek = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const el = audioRef.current;
    const canvas = canvasRef.current;
    if (!el || !canvas || !duration) return;
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    el.currentTime = ratio * duration;
    setProgress(ratio);
  };

  const toggleRate = () => {
    const next: 1 | 1.25 = rate === 1 ? 1.25 : 1;
    setRate(next);
    if (audioRef.current) audioRef.current.playbackRate = next;
  };

  return (
    <div className={`rounded-md border border-arcade-border bg-arcade-deep ${compact ? "p-2" : "p-2.5"}`}>
      {audioUrl && (
        <audio
          ref={audioRef}
          src={audioUrl}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => {
            setPlaying(false);
            setProgress(0);
          }}
          onLoadedMetadata={(e) => setDuration(e.currentTarget.duration || 0)}
          onTimeUpdate={(e) => {
            const d = e.currentTarget.duration || 0;
            setProgress(d > 0 ? e.currentTarget.currentTime / d : 0);
          }}
        />
      )}

      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={togglePlay}
          disabled={!audioUrl}
          className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-arcade-border bg-arcade-card text-white transition hover:border-white disabled:opacity-40"
          title={playing ? "Pause" : "Play"}
        >
          {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5 translate-x-[1px]" />}
        </button>

        <canvas
          ref={canvasRef}
          width={360}
          height={compact ? 36 : 56}
          onClick={handleSeek}
          className="h-auto w-full flex-1 cursor-pointer rounded border border-arcade-border/60"
        />

        {!compact && (
          <button
            type="button"
            onClick={toggleRate}
            className="rounded border border-arcade-border bg-arcade-card px-1.5 py-1 font-mono text-[10px] font-semibold text-slate-300 hover:border-slate-400"
          >
            {rate}x
          </button>
        )}
      </div>

      <div className="mt-1.5 flex items-center justify-between font-mono text-[10px] text-slate-400">
        <span>{audioUrl ? label || `${duration.toFixed(2)}s` : "Audio cleared — click RUN to regenerate"}</span>
        <div className="flex flex-wrap gap-1.5">
          {anomalies.map((m, idx) => (
            <span
              key={idx}
              title={m.detail}
              className={`rounded px-1.5 py-0.5 font-semibold uppercase ${
                m.kind === "dead_air"
                  ? "bg-amber-500/20 text-amber-300"
                  : "bg-red-500/20 text-red-300"
              }`}
            >
              {m.kind.replace("_", " ")}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
