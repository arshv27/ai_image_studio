"use client";

import { useState } from "react";
import { AlertCircle, Bot, ChevronDown, ChevronUp, Sparkles, User } from "lucide-react";
import { clsx } from "clsx";

import type { Message } from "@/types";

export function MessageBubble({ message }: { message: Message }) {
  const [showPrompt, setShowPrompt] = useState(false);
  const isUser = message.role === "user";
  const isError = message.kind === "error";
  const isLoading = message.kind === "loading";

  return (
    <div
      className={clsx(
        "flex gap-2.5 animate-slide-up",
        isUser ? "flex-row-reverse" : "flex-row",
      )}
    >
      <div
        className={clsx(
          "flex-shrink-0 w-7 h-7 rounded-full flex items-center justify-center",
          isUser
            ? "bg-studio-accent"
            : isError
              ? "bg-red-500/20"
              : "bg-gradient-to-br from-studio-accent to-purple-500",
        )}
      >
        {isUser ? (
          <User className="w-3.5 h-3.5 text-white" />
        ) : isError ? (
          <AlertCircle className="w-3.5 h-3.5 text-red-400" />
        ) : (
          <Bot className="w-3.5 h-3.5 text-white" />
        )}
      </div>

      <div
        className={clsx(
          "max-w-[88%] rounded-2xl px-3.5 py-2",
          isUser
            ? "bg-studio-accent text-white rounded-tr-md"
            : isError
              ? "bg-red-500/10 text-red-300 border border-red-500/20 rounded-tl-md"
              : "bg-studio-border text-studio-text rounded-tl-md",
        )}
      >
        {isLoading ? (
          <div className="typing-indicator flex gap-1 py-1">
            <span className="w-1.5 h-1.5 bg-studio-text-muted rounded-full" />
            <span className="w-1.5 h-1.5 bg-studio-text-muted rounded-full" />
            <span className="w-1.5 h-1.5 bg-studio-text-muted rounded-full" />
          </div>
        ) : (
          <>
            <p className="text-sm leading-relaxed whitespace-pre-wrap">
              {message.content}
            </p>

            {message.imageUrl && (
              <img
                src={message.imageUrl}
                alt=""
                className="mt-2 max-w-full max-h-48 rounded-lg"
              />
            )}

            {message.prompt && (
              <div className="mt-2 pt-2 border-t border-white/10">
                <button
                  onClick={() => setShowPrompt((v) => !v)}
                  className="flex items-center gap-1.5 text-xs text-white/70 hover:text-white transition-colors"
                >
                  <Sparkles className="w-3 h-3" />
                  <span>Prompt sent to model</span>
                  {showPrompt ? (
                    <ChevronUp className="w-3 h-3" />
                  ) : (
                    <ChevronDown className="w-3 h-3" />
                  )}
                </button>
                {showPrompt && (
                  <p className="mt-2 text-xs text-white/60 italic leading-relaxed">
                    {message.prompt}
                  </p>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
