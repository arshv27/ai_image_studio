"use client";

import { Clock } from "lucide-react";
import { clsx } from "clsx";

import { useStore } from "@/store/useStore";

const LABELS: Record<string, string> = {
  generate: "Generated",
  edit_local: "Local edit",
  edit_global: "Global edit",
};

export function HistoryStrip() {
  const history = useStore((s) => s.history);
  const currentIndex = useStore((s) => s.currentIndex);
  const goToIndex = useStore((s) => s.goToIndex);

  if (history.length === 0) {
    return (
      <div className="h-20 flex items-center justify-center bg-studio-surface px-4">
        <div className="flex items-center gap-2 text-xs text-studio-text-muted">
          <Clock className="w-3.5 h-3.5" />
          <span>Edits will appear here as a non-destructive timeline</span>
        </div>
      </div>
    );
  }

  return (
    <div className="h-24 bg-studio-surface px-4 py-2">
      <div className="flex items-center justify-between mb-1.5">
        <div className="flex items-center gap-1.5 text-[11px] font-medium text-studio-text-muted">
          <Clock className="w-3 h-3" />
          Timeline · {history.length} step{history.length === 1 ? "" : "s"}
        </div>
      </div>

      <div className="flex gap-1.5 overflow-x-auto scrollbar-thin pb-1">
        {history.map((entry, i) => {
          const isActive = i === currentIndex;
          const isFuture = i > currentIndex;
          return (
            <button
              key={entry.id}
              onClick={() => goToIndex(i)}
              title={entry.prompt || LABELS[entry.intent ?? ""] || "Step"}
              className={clsx(
                "history-item flex-shrink-0 w-14 h-14 rounded-lg overflow-hidden relative",
                "border-2 transition-all",
                isActive
                  ? "border-studio-accent"
                  : isFuture
                    ? "border-transparent opacity-50"
                    : "border-transparent hover:border-studio-border",
              )}
            >
              <img
                src={entry.asset.url}
                alt={`Step ${i + 1}`}
                className="w-full h-full object-cover"
                loading="lazy"
              />
              <span className="absolute bottom-0 left-0 right-0 bg-black/60 text-[9px] text-white tabular-nums py-0.5">
                {i + 1}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
