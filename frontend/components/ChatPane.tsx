"use client";

import { useEffect, useRef, useState } from "react";
import { ImagePlus, Send, Sparkles } from "lucide-react";
import { clsx } from "clsx";

import { useCurrentAsset, useStore } from "@/store/useStore";
import { runChatTurn, uploadAndUse } from "@/lib/orchestrator";
import { MessageBubble } from "./MessageBubble";

const SUGGESTIONS_NEW = [
  "A cozy cabin in a snowy pine forest at sunset",
  "An astronaut floating in a galaxy of jellyfish",
  "A cyberpunk cat on a neon Tokyo street",
];

const SUGGESTIONS_EDIT = [
  "Make it night with neon lighting",
  "Turn the background into a beach",
  "Replace it with a watercolor painting",
];

export function ChatPane() {
  const messages = useStore((s) => s.messages);
  const isBusy = useStore((s) => s.isBusy);
  const asset = useCurrentAsset();
  const selection = useStore((s) => s.selection);

  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (!textareaRef.current) return;
    textareaRef.current.style.height = "auto";
    textareaRef.current.style.height = `${Math.min(
      textareaRef.current.scrollHeight,
      140,
    )}px`;
  }, [input]);

  const submit = async (text?: string) => {
    const message = (text ?? input).trim();
    if (!message || isBusy) return;
    setInput("");
    await runChatTurn({ message });
  };

  const onKey = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  };

  const onUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) await uploadAndUse(file);
    if (fileRef.current) fileRef.current.value = "";
  };

  const suggestions = asset ? SUGGESTIONS_EDIT : SUGGESTIONS_NEW;
  const placeholder = asset
    ? selection.mask || selection.points.length > 0 || selection.box
      ? "Describe the change for the selection…"
      : "Describe an edit, or click an object on the canvas to select it"
    : "Describe an image to generate…";

  return (
    <div className="flex flex-col h-full">
      <div className="flex-1 overflow-y-auto p-4 space-y-3 scrollbar-thin">
        {messages.length === 0 ? (
          <EmptyState onPick={submit} suggestions={suggestions} />
        ) : (
          messages.map((m) => <MessageBubble key={m.id} message={m} />)
        )}
        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
        className="flex-shrink-0 p-3 border-t border-studio-border"
      >
        {messages.length > 0 && (
          <div className="flex flex-wrap gap-1.5 mb-2">
            {suggestions.slice(0, 2).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => submit(s)}
                disabled={isBusy}
                className="text-[11px] px-2 py-1 rounded-full bg-studio-border text-studio-text-muted hover:text-studio-text hover:bg-studio-border/80 transition-colors"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <div className="flex items-end gap-2">
          <input
            ref={fileRef}
            type="file"
            accept="image/*"
            onChange={onUpload}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            disabled={isBusy}
            title="Upload an image"
            className={clsx(
              "flex-shrink-0 p-2.5 rounded-xl transition-colors",
              isBusy
                ? "bg-studio-border text-studio-text-muted cursor-not-allowed"
                : "bg-studio-border text-studio-text-muted hover:text-studio-text",
            )}
          >
            <ImagePlus className="w-5 h-5" />
          </button>

          <div className="flex-1 relative">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKey}
              placeholder={placeholder}
              disabled={isBusy}
              rows={1}
              className={clsx(
                "w-full px-4 py-2.5 bg-studio-border rounded-xl resize-none",
                "text-sm text-studio-text placeholder-studio-text-muted",
                "focus:outline-none focus:ring-2 focus:ring-studio-accent/50 scrollbar-thin",
                isBusy && "opacity-60",
              )}
            />
          </div>

          <button
            type="submit"
            disabled={!input.trim() || isBusy}
            className={clsx(
              "flex-shrink-0 p-2.5 rounded-xl transition-colors",
              input.trim() && !isBusy
                ? "bg-studio-accent text-white hover:bg-studio-accent-hover"
                : "bg-studio-border text-studio-text-muted cursor-not-allowed",
            )}
          >
            <Send className="w-5 h-5" />
          </button>
        </div>
      </form>
    </div>
  );
}

function EmptyState({
  onPick,
  suggestions,
}: {
  onPick: (s: string) => void;
  suggestions: string[];
}) {
  return (
    <div className="h-full flex flex-col items-center justify-center text-center px-4">
      <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-studio-accent to-purple-500 flex items-center justify-center mb-3">
        <Sparkles className="w-7 h-7 text-white" />
      </div>
      <h2 className="text-base font-medium text-studio-text mb-1">
        Generate & edit images with chat
      </h2>
      <p className="text-sm text-studio-text-muted max-w-xs">
        Describe what you want, then click anywhere on the result to refine just that part.
      </p>
      <div className="mt-5 space-y-1.5 w-full max-w-xs">
        {suggestions.map((s) => (
          <button
            key={s}
            onClick={() => onPick(s)}
            className="w-full text-left px-3 py-2 rounded-lg text-xs text-studio-text-muted hover:text-studio-text bg-studio-border/50 hover:bg-studio-border transition-colors"
          >
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}
