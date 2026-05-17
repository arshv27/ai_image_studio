"use client";

/** Canvas + overlays. Hosts the drawing surface, toolbar, and hints. */
import { useEffect } from "react";

import { Canvas } from "./Canvas";
import { CanvasToolbar } from "./CanvasToolbar";
import { CanvasHints } from "./CanvasHints";
import { useStore } from "@/store/useStore";
import { uploadAndUse } from "@/lib/orchestrator";

export function CanvasPane() {
  const undo = useStore((s) => s.undo);
  const redo = useStore((s) => s.redo);
  const clearSelection = useStore((s) => s.clearSelection);

  // Global keyboard shortcuts
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const meta = e.metaKey || e.ctrlKey;
      if (meta && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) redo();
        else undo();
      } else if (e.key === "Escape") {
        clearSelection();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undo, redo, clearSelection]);

  // Drag-and-drop image upload
  const onDragOver = (e: React.DragEvent) => {
    e.preventDefault();
  };
  const onDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (file && file.type.startsWith("image/")) {
      await uploadAndUse(file);
    }
  };

  return (
    <div
      className="relative w-full h-full"
      onDragOver={onDragOver}
      onDrop={onDrop}
    >
      <Canvas />
      <CanvasToolbar />
      <CanvasHints />
    </div>
  );
}
