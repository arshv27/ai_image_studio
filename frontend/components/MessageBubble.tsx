"use client";

import { clsx } from "clsx";
import { User, Bot, AlertCircle, Sparkles, ChevronDown, ChevronUp } from "lucide-react";
import type { Message } from "@/types";
import { useState } from "react";

interface MessageBubbleProps {
  message: Message;
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const [showEnhanced, setShowEnhanced] = useState(false);
  const isUser = message.role === "user";
  const isError = message.type === "error";
  const isLoading = message.type === "loading";

  return (
    <div
      className={clsx(
        "flex gap-3 animate-slide-up",
        isUser ? "flex-row-reverse" : "flex-row"
      )}
    >
      {/* Avatar */}
      <div
        className={clsx(
          "flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center",
          isUser
            ? "bg-studio-accent"
            : isError
            ? "bg-red-500/20"
            : "bg-gradient-to-br from-studio-accent to-purple-500"
        )}
      >
        {isUser ? (
          <User className="w-4 h-4 text-white" />
        ) : isError ? (
          <AlertCircle className="w-4 h-4 text-red-400" />
        ) : (
          <Bot className="w-4 h-4 text-white" />
        )}
      </div>

      {/* Message Content */}
      <div
        className={clsx(
          "max-w-[85%] rounded-2xl px-4 py-2.5",
          isUser
            ? "bg-studio-accent text-white rounded-tr-md"
            : isError
            ? "bg-red-500/10 text-red-400 border border-red-500/20 rounded-tl-md"
            : "bg-studio-border text-studio-text rounded-tl-md"
        )}
      >
        {isLoading ? (
          <div className="typing-indicator flex gap-1 py-1">
            <span className="w-2 h-2 bg-studio-text-muted rounded-full" />
            <span className="w-2 h-2 bg-studio-text-muted rounded-full" />
            <span className="w-2 h-2 bg-studio-text-muted rounded-full" />
          </div>
        ) : (
          <>
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {message.content}
            </p>

            {/* Enhanced Prompt Display */}
            {message.enhancedPrompt && (
              <div className="mt-2 pt-2 border-t border-white/10">
                <button
                  onClick={() => setShowEnhanced(!showEnhanced)}
                  className="flex items-center gap-1.5 text-xs text-white/70 hover:text-white transition-colors"
                >
                  <Sparkles className="w-3 h-3" />
                  <span>Enhanced prompt</span>
                  {showEnhanced ? (
                    <ChevronUp className="w-3 h-3" />
                  ) : (
                    <ChevronDown className="w-3 h-3" />
                  )}
                </button>
                {showEnhanced && (
                  <p className="mt-2 text-xs text-white/60 italic leading-relaxed">
                    {message.enhancedPrompt}
                  </p>
                )}
              </div>
            )}

            {/* Image Preview (if message contains image) */}
            {message.imageUrl && (
              <div className="mt-2">
                <img
                  src={message.imageUrl}
                  alt="Generated"
                  className="max-w-full rounded-lg"
                />
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
