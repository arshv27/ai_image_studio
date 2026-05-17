"use client";

/** Floating toolbar over the canvas: selection tool, clear, undo/redo, download. */
import {
  Download,
  Hand,
  MousePointer2,
  Redo2,
  Square,
  Undo2,
  XCircle,
} from "lucide-react";
import { clsx } from "clsx";

import { useCurrentAsset, useStore } from "@/store/useStore";
import { downloadUrl } from "@/lib/utils";

interface ToolButton {
  tool: "point" | "box" | "none";
  icon: typeof MousePointer2;
  label: string;
}

const TOOLS: ToolButton[] = [
  { tool: "point", icon: MousePointer2, label: "Click to select object" },
  { tool: "box", icon: Square, label: "Drag a box around region" },
  { tool: "none", icon: Hand, label: "Pan only" },
];

export function CanvasToolbar() {
  const asset = useCurrentAsset();
  const tool = useStore((s) => s.tool);
  const setTool = useStore((s) => s.setTool);
  const selection = useStore((s) => s.selection);
  const clearSelection = useStore((s) => s.clearSelection);
  const undo = useStore((s) => s.undo);
  const redo = useStore((s) => s.redo);
  const canUndo = useStore((s) => s.canUndo());
  const canRedo = useStore((s) => s.canRedo());
  const history = useStore((s) => s.history);
  const currentIndex = useStore((s) => s.currentIndex);

  if (!asset) return null;

  const hasSelection =
    selection.mask || selection.points.length > 0 || selection.box;

  return (
    <div className="absolute top-4 left-1/2 -translate-x-1/2 flex items-center gap-1 px-2 py-1.5 bg-studio-surface/95 backdrop-blur rounded-xl border border-studio-border shadow-lg">
      {TOOLS.map(({ tool: t, icon: Icon, label }) => (
        <button
          key={t}
          onClick={() => setTool(t)}
          title={label}
          className={clsx(
            "p-2 rounded-lg transition-colors",
            tool === t
              ? "bg-studio-accent text-white"
              : "text-studio-text-muted hover:text-studio-text hover:bg-studio-border",
          )}
        >
          <Icon className="w-4 h-4" />
        </button>
      ))}

      <Divider />

      <button
        disabled={!hasSelection}
        onClick={clearSelection}
        title="Clear selection (Esc)"
        className={clsx(
          "p-2 rounded-lg transition-colors flex items-center gap-1.5",
          hasSelection
            ? "text-studio-text-muted hover:text-studio-text hover:bg-studio-border"
            : "text-studio-text-muted/40 cursor-not-allowed",
        )}
      >
        <XCircle className="w-4 h-4" />
      </button>

      <Divider />

      <button
        disabled={!canUndo}
        onClick={undo}
        title="Undo (⌘Z)"
        className={clsx(
          "p-2 rounded-lg transition-colors",
          canUndo
            ? "text-studio-text-muted hover:text-studio-text hover:bg-studio-border"
            : "text-studio-text-muted/40 cursor-not-allowed",
        )}
      >
        <Undo2 className="w-4 h-4" />
      </button>
      <span className="px-1.5 text-xs text-studio-text-muted tabular-nums">
        {Math.max(0, currentIndex + 1)}/{history.length}
      </span>
      <button
        disabled={!canRedo}
        onClick={redo}
        title="Redo (⌘⇧Z)"
        className={clsx(
          "p-2 rounded-lg transition-colors",
          canRedo
            ? "text-studio-text-muted hover:text-studio-text hover:bg-studio-border"
            : "text-studio-text-muted/40 cursor-not-allowed",
        )}
      >
        <Redo2 className="w-4 h-4" />
      </button>

      <Divider />

      <button
        onClick={() => downloadUrl(asset.url, `studio-${Date.now()}.png`)}
        title="Download image"
        className="p-2 rounded-lg text-studio-text-muted hover:text-studio-text hover:bg-studio-border transition-colors"
      >
        <Download className="w-4 h-4" />
      </button>
    </div>
  );
}

function Divider() {
  return <div className="w-px h-5 bg-studio-border mx-1" />;
}
