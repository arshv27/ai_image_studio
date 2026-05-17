"use client";

/** Contextual hints that float over the canvas as the user works. */
import { useStore } from "@/store/useStore";
import { Brush, Loader2, MousePointer2, Square } from "lucide-react";

export function CanvasHints() {
  const tool = useStore((s) => s.tool);
  const selection = useStore((s) => s.selection);
  const isBusy = useStore((s) => s.isBusy);
  const busyMessage = useStore((s) => s.busyMessage);

  const hasSelection =
    selection.mask || selection.points.length > 0 || selection.box;

  return (
    <>
      {/* Selection state banner */}
      {hasSelection && (
        <div className="pointer-events-none absolute bottom-20 left-1/2 -translate-x-1/2 px-3 py-1.5 bg-studio-accent/15 backdrop-blur-sm rounded-full text-xs text-studio-accent border border-studio-accent/30 flex items-center gap-1.5">
          <Brush className="w-3 h-3" />
          {selection.points.length > 0 && (
            <span>
              {selection.points.filter((p) => p.positive).length} +
              {selection.points.filter((p) => !p.positive).length > 0 &&
                ` / ${selection.points.filter((p) => !p.positive).length} −`}{" "}
              point{selection.points.length === 1 ? "" : "s"}
            </span>
          )}
          {selection.box && selection.points.length === 0 && (
            <span>Box selection</span>
          )}
          <span className="text-studio-text-muted ml-1">
            Describe the change in chat →
          </span>
        </div>
      )}

      {/* Tool hint */}
      {!hasSelection && !isBusy && (
        <div className="pointer-events-none absolute bottom-20 left-1/2 -translate-x-1/2 px-3 py-1.5 bg-studio-surface/90 backdrop-blur-sm rounded-full text-xs text-studio-text-muted border border-studio-border flex items-center gap-1.5">
          {tool === "point" && (
            <>
              <MousePointer2 className="w-3 h-3" />
              Click an object to select it · Shift-click to subtract · Right-click to undo
            </>
          )}
          {tool === "box" && (
            <>
              <Square className="w-3 h-3" />
              Drag a box around the region you want to edit
            </>
          )}
          {tool === "none" && <span>Drag to pan · Scroll to zoom</span>}
        </div>
      )}

      {/* Busy banner */}
      {isBusy && busyMessage && (
        <div className="pointer-events-none absolute top-4 right-4 px-3 py-1.5 bg-studio-surface/95 backdrop-blur-sm rounded-full text-xs text-studio-text border border-studio-border flex items-center gap-2 shadow-lg">
          <Loader2 className="w-3.5 h-3.5 animate-spin text-studio-accent" />
          {busyMessage}
        </div>
      )}
    </>
  );
}
