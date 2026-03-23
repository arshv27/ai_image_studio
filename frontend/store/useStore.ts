import { create } from "zustand";
import type { AppState, Message, HistoryItem, MaskData, ImageDimensions } from "@/types";

const generateId = () => Math.random().toString(36).substring(2, 15);

export const useStore = create<AppState>((set, get) => ({
  messages: [],
  currentImage: null,
  currentImageDimensions: null,
  history: [],
  activeMask: null,
  isLoading: false,
  error: null,

  addMessage: (message) => {
    const newMessage: Message = {
      ...message,
      id: generateId(),
      timestamp: new Date(),
    };
    set((state) => ({
      messages: [...state.messages, newMessage],
    }));
    return newMessage.id;
  },

  updateMessage: (id, updates) => {
    set((state) => ({
      messages: state.messages.map((msg) =>
        msg.id === id ? { ...msg, ...updates } : msg
      ),
    }));
  },

  removeMessage: (id) => {
    set((state) => ({
      messages: state.messages.filter((msg) => msg.id !== id),
    }));
  },

  setCurrentImage: (imageUrl, dimensions) => {
    const state = get();
    
    if (state.currentImage && imageUrl && state.currentImage !== imageUrl) {
      const existingPrompt = state.messages
        .filter((m) => m.role === "user" && m.type === "text")
        .pop()?.content;
      
      set((state) => ({
        history: [
          ...state.history,
          {
            id: generateId(),
            imageUrl: state.currentImage!,
            prompt: existingPrompt,
            timestamp: new Date(),
          },
        ],
      }));
    }
    
    set({
      currentImage: imageUrl,
      currentImageDimensions: dimensions || null,
      activeMask: null,
    });
  },

  addToHistory: (imageUrl, prompt) => {
    const newItem: HistoryItem = {
      id: generateId(),
      imageUrl,
      prompt,
      timestamp: new Date(),
    };
    set((state) => ({
      history: [...state.history, newItem],
    }));
  },

  setHistoryImage: (id) => {
    const state = get();
    const historyItem = state.history.find((item) => item.id === id);
    if (historyItem) {
      set({
        currentImage: historyItem.imageUrl,
        activeMask: null,
      });
    }
  },

  setActiveMask: (mask) => {
    set({ activeMask: mask });
  },

  setLoading: (loading) => {
    set({ isLoading: loading });
  },

  setError: (error) => {
    set({ error });
  },

  clearChat: () => {
    set({
      messages: [],
      currentImage: null,
      currentImageDimensions: null,
      history: [],
      activeMask: null,
      error: null,
    });
  },
}));
