"use client";

import { useStore } from "@/store/useStore";
import { Clock, Trash2 } from "lucide-react";
import { clsx } from "clsx";

export function HistoryStrip() {
  const { history, currentImage, setHistoryImage } = useStore();

  if (history.length === 0) {
    return (
      <div className="h-24 flex items-center justify-center bg-studio-surface px-4">
        <div className="flex items-center gap-2 text-sm text-studio-text-muted">
          <Clock className="w-4 h-4" />
          <span>Your image history will appear here</span>
        </div>
      </div>
    );
  }

  return (
    <div className="h-24 bg-studio-surface px-4 py-3">
      <div className="flex items-center gap-2 mb-2">
        <Clock className="w-3.5 h-3.5 text-studio-text-muted" />
        <span className="text-xs font-medium text-studio-text-muted">
          History ({history.length})
        </span>
      </div>

      <div className="flex gap-2 overflow-x-auto scrollbar-thin pb-1">
        {history.map((item, index) => {
          const isActive = item.imageUrl === currentImage;
          return (
            <button
              key={item.id}
              onClick={() => setHistoryImage(item.id)}
              className={clsx(
                "history-item flex-shrink-0 w-14 h-14 rounded-lg overflow-hidden border-2 transition-all",
                isActive
                  ? "border-studio-accent"
                  : "border-transparent hover:border-studio-border"
              )}
              title={item.prompt || `Image ${index + 1}`}
            >
              <img
                src={item.imageUrl}
                alt={item.prompt || `History ${index + 1}`}
                className="w-full h-full object-cover"
              />
            </button>
          );
        })}
      </div>
    </div>
  );
}
