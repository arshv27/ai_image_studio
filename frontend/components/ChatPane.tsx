"use client";

import { useState, useRef, useEffect } from "react";
import { Send, ImagePlus, Loader2 } from "lucide-react";
import { useStore } from "@/store/useStore";
import { MessageBubble } from "./MessageBubble";
import { clsx } from "clsx";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function ChatPane() {
  const [input, setInput] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const {
    messages,
    currentImage,
    activeMask,
    addMessage,
    updateMessage,
    setCurrentImage,
    setActiveMask,
    setLoading,
    isLoading,
  } = useStore();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        120
      )}px`;
    }
  }, [input]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isSubmitting) return;

    const userMessage = input.trim();
    setInput("");
    setIsSubmitting(true);
    setLoading(true);

    addMessage({
      role: "user",
      type: "text",
      content: userMessage,
    });

    const loadingMsgId = Math.random().toString(36).substring(2, 15);
    addMessage({
      role: "assistant",
      type: "loading",
      content: "",
    });

    try {
      // Get the LATEST state to avoid stale closure issues
      const latestState = useStore.getState();
      const latestImage = latestState.currentImage;
      const latestMask = latestState.activeMask;
      
      const response = await fetch(`${API_BASE_URL}/api/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          message: userMessage,
          currentImage: latestImage,
          activeMask: latestMask?.imageData || null,
          history: messages.slice(-10).map((m) => ({
            role: m.role,
            content: m.content,
          })),
        }),
      });

      if (!response.ok) {
        throw new Error("Failed to get response from server");
      }

      const data = await response.json();

      const lastMsg = useStore.getState().messages.find(
        (m) => m.type === "loading"
      );
      if (lastMsg) {
        updateMessage(lastMsg.id, {
          type: "text",
          content: data.message,
          enhancedPrompt: data.enhancedPrompt,
        });
      }

      // Always clear mask first to prevent stale masks
      setActiveMask(null);
      
      if (data.imageUrl) {
        // Edit succeeded - update image
        setCurrentImage(data.imageUrl, data.dimensions);
      }
    } catch (error) {
      const lastMsg = useStore.getState().messages.find(
        (m) => m.type === "loading"
      );
      if (lastMsg) {
        updateMessage(lastMsg.id, {
          type: "error",
          content:
            error instanceof Error
              ? error.message
              : "An unexpected error occurred. Please try again.",
        });
      }
    } finally {
      setIsSubmitting(false);
      setLoading(false);
    }
  };

  const handleImageUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith("image/")) {
      addMessage({
        role: "assistant",
        type: "error",
        content: "Please upload a valid image file.",
      });
      return;
    }

    setIsSubmitting(true);
    setLoading(true);

    const reader = new FileReader();
    reader.onload = async () => {
      const base64 = reader.result as string;

      addMessage({
        role: "user",
        type: "image",
        content: "Uploaded an image",
        imageUrl: base64,
      });

      try {
        const response = await fetch(`${API_BASE_URL}/api/upload`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            image: base64,
          }),
        });

        if (!response.ok) {
          throw new Error("Failed to upload image");
        }

        const data = await response.json();
        setCurrentImage(data.imageUrl, data.dimensions);

        addMessage({
          role: "assistant",
          type: "text",
          content:
            "I've loaded your image. You can click on any part of it to select an area, or describe what changes you'd like to make.",
        });
      } catch (error) {
        addMessage({
          role: "assistant",
          type: "error",
          content:
            error instanceof Error
              ? error.message
              : "Failed to process the uploaded image.",
        });
      } finally {
        setIsSubmitting(false);
        setLoading(false);
      }
    };

    reader.readAsDataURL(file);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <div className="flex flex-col h-full">
      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4 scrollbar-thin">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-4">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-studio-accent to-purple-500 flex items-center justify-center mb-4">
              <ImagePlus className="w-8 h-8 text-white" />
            </div>
            <h2 className="text-lg font-medium text-studio-text mb-2">
              Welcome to AI Image Studio
            </h2>
            <p className="text-sm text-studio-text-muted max-w-xs">
              Describe what you want to create, or upload an image to start
              editing. I'll help bring your vision to life.
            </p>
            <div className="mt-6 space-y-2 text-xs text-studio-text-muted">
              <p>Try saying:</p>
              <div className="space-y-1">
                <p className="px-3 py-1.5 bg-studio-border rounded-full">
                  "A cyberpunk cityscape at night"
                </p>
                <p className="px-3 py-1.5 bg-studio-border rounded-full">
                  "A cozy cabin in a snowy forest"
                </p>
              </div>
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <MessageBubble key={message.id} message={message} />
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div className="flex-shrink-0 p-4 border-t border-studio-border">
        <form onSubmit={handleSubmit} className="flex items-end gap-2">
          {/* Image Upload Button */}
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            onChange={handleImageUpload}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={isSubmitting}
            className={clsx(
              "flex-shrink-0 p-2.5 rounded-xl transition-colors",
              isSubmitting
                ? "bg-studio-border text-studio-text-muted cursor-not-allowed"
                : "bg-studio-border text-studio-text-muted hover:text-studio-text hover:bg-studio-border/80"
            )}
            title="Upload image"
          >
            <ImagePlus className="w-5 h-5" />
          </button>

          {/* Text Input */}
          <div className="flex-1 relative">
            <textarea
              ref={textareaRef}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Describe what you want to create..."
              disabled={isSubmitting}
              rows={1}
              className={clsx(
                "w-full px-4 py-2.5 pr-12 bg-studio-border rounded-xl resize-none",
                "text-sm text-studio-text placeholder-studio-text-muted",
                "focus:outline-none focus:ring-2 focus:ring-studio-accent/50",
                "scrollbar-thin",
                isSubmitting && "opacity-50 cursor-not-allowed"
              )}
            />
          </div>

          {/* Submit Button */}
          <button
            type="submit"
            disabled={!input.trim() || isSubmitting}
            className={clsx(
              "flex-shrink-0 p-2.5 rounded-xl transition-all",
              input.trim() && !isSubmitting
                ? "bg-studio-accent text-white hover:bg-studio-accent-hover"
                : "bg-studio-border text-studio-text-muted cursor-not-allowed"
            )}
          >
            {isSubmitting ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
