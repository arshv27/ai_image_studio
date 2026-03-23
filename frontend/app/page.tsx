"use client";

import { ChatPane } from "@/components/ChatPane";
import { CanvasPane } from "@/components/CanvasPane";
import { HistoryStrip } from "@/components/HistoryStrip";
import { useStore } from "@/store/useStore";
import { Sparkles } from "lucide-react";

export default function Home() {
  const clearChat = useStore((state) => state.clearChat);

  return (
    <div className="h-screen w-screen flex flex-col bg-studio-bg">
      {/* Header */}
      <header className="flex-shrink-0 h-14 border-b border-studio-border bg-studio-surface flex items-center justify-between px-4">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-studio-accent to-purple-500 flex items-center justify-center">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <h1 className="text-lg font-semibold text-studio-text">
            AI Image Studio
          </h1>
        </div>
        <button
          onClick={clearChat}
          className="px-3 py-1.5 text-sm text-studio-text-muted hover:text-studio-text hover:bg-studio-border rounded-md transition-colors"
        >
          New Session
        </button>
      </header>

      {/* Main Content - Split Pane */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Pane - Chat */}
        <div className="w-[400px] min-w-[350px] max-w-[500px] border-r border-studio-border flex flex-col bg-studio-surface">
          <ChatPane />
        </div>

        {/* Right Pane - Canvas & History */}
        <div className="flex-1 flex flex-col bg-studio-bg">
          {/* Canvas Area */}
          <div className="flex-1 overflow-hidden">
            <CanvasPane />
          </div>

          {/* History Strip */}
          <div className="flex-shrink-0 border-t border-studio-border">
            <HistoryStrip />
          </div>
        </div>
      </div>
    </div>
  );
}
