interface Props {
  color?: string;
  dual?: boolean;
  bars?: number;
  heightClass?: string;
  compact?: boolean;
  label?: string;
}

/** Shared retro-arcade equalizer wave loader used identically across all BossBench views. */
export function LoadingWave({
  color = "#FF6B2B",
  dual = false,
  bars = 24,
  heightClass = "h-12",
  compact = false,
  label,
}: Props) {
  return (
    <div className={`flex flex-col items-center justify-center ${compact ? "gap-1" : "gap-2.5"}`}>
      <div className={`flex items-center ${compact ? "h-5 gap-[2.5px]" : `${heightClass} gap-[4px]`}`}>
        {Array.from({ length: bars }).map((_, i) => {
          const barColor = dual ? (i % 2 === 0 ? "#FF6B2B" : "#38BDF8") : color;
          return (
            <span
              key={i}
              className={`wave-bar rounded-full ${compact ? "h-4 w-[3px]" : "h-full w-[4px]"}`}
              style={{
                backgroundColor: barColor,
                boxShadow: compact ? undefined : `0 0 8px ${barColor}66`,
                animationDelay: `${i * 55}ms`,
              }}
            />
          );
        })}
      </div>
      {label && (
        <span className="font-mono text-[11px] font-semibold tracking-wide text-slate-200 animate-pulse">
          {label}
        </span>
      )}
    </div>
  );
}
