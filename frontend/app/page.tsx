"use client";

import { Sparkles } from "lucide-react";

import { ChatPane } from "@/components/ChatPane";
import { CanvasPane } from "@/components/CanvasPane";
import { HistoryStrip } from "@/components/HistoryStrip";
import { useStore } from "@/store/useStore";

export default function Home() {
  const resetSession = useStore((s) => s.resetSession);

  return (
    <div className="h-screen w-screen flex flex-col bg-studio-bg">
      <header className="flex-shrink-0 h-12 border-b border-studio-border bg-studio-surface flex items-center justify-between px-4">
        <div className="flex items-center gap-2.5">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-studio-accent to-purple-500 flex items-center justify-center">
            <Sparkles className="w-3.5 h-3.5 text-white" />
          </div>
          <h1 className="text-sm font-semibold text-studio-text tracking-tight">
            AI Image Studio
          </h1>
        </div>
        <button
          onClick={resetSession}
          className="px-2.5 py-1 text-xs text-studio-text-muted hover:text-studio-text hover:bg-studio-border rounded-md transition-colors"
        >
          New session
        </button>
      </header>

      <div className="flex-1 flex overflow-hidden">
        <div className="w-[380px] min-w-[320px] max-w-[480px] border-r border-studio-border flex flex-col bg-studio-surface">
          <ChatPane />
        </div>

        <div className="flex-1 flex flex-col bg-studio-bg overflow-hidden">
          <div className="flex-1 overflow-hidden">
            <CanvasPane />
          </div>
          <div className="flex-shrink-0 border-t border-studio-border">
            <HistoryStrip />
          </div>
        </div>
      </div>
    </div>
  );
}
