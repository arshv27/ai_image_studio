/**
 * Application state.
 *
 * The image is referenced by an AssetRef (URL + id). We keep an explicit
 * editing timeline so undo/redo and the history strip both read from the same
 * source of truth. `currentIndex` points at the asset currently shown.
 */
import { create } from "zustand";
import { devtools } from "zustand/middleware";

import type {
  AssetRef,
  HistoryEntry,
  Intent,
  MaskResult,
  Message,
  SegmentPoint,
  TargetBox,
} from "@/types";
import { genId } from "@/lib/utils";

export type SelectionTool = "point" | "box" | "none";

export interface Selection {
  points: SegmentPoint[];
  box: TargetBox | null;
  mask: MaskResult | null;
  /** the asset_id the selection was computed against — invalidated on history nav */
  assetId: string | null;
}

export interface State {
  // Chat
  messages: Message[];

  // Editing timeline
  history: HistoryEntry[];
  currentIndex: number; // -1 when there is no image yet

  // Current selection (mask refinement state)
  selection: Selection;
  tool: SelectionTool;

  // UI flags
  isBusy: boolean;
  busyMessage: string;
}

export interface Actions {
  // Messages
  addMessage: (msg: Omit<Message, "id" | "timestamp">) => string;
  updateMessage: (id: string, patch: Partial<Message>) => void;
  removeMessage: (id: string) => void;
  resetSession: () => void;

  // Asset / history navigation
  pushAsset: (asset: AssetRef, info?: { prompt?: string; intent?: Intent }) => void;
  goToIndex: (idx: number) => void;
  undo: () => void;
  redo: () => void;
  canUndo: () => boolean;
  canRedo: () => boolean;

  // Selection
  setTool: (tool: SelectionTool) => void;
  clearSelection: () => void;
  setSelectionMask: (mask: MaskResult, assetId: string) => void;
  setSelectionPoints: (points: SegmentPoint[]) => void;
  setSelectionBox: (box: TargetBox | null) => void;

  // Loading state
  setBusy: (busy: boolean, message?: string) => void;
}

const initialSelection: Selection = {
  points: [],
  box: null,
  mask: null,
  assetId: null,
};

export const useStore = create<State & Actions>()(
  devtools((set, get) => ({
    messages: [],
    history: [],
    currentIndex: -1,
    selection: initialSelection,
    tool: "point",
    isBusy: false,
    busyMessage: "",

    addMessage: (msg) => {
      const id = genId();
      const message: Message = { ...msg, id, timestamp: Date.now() };
      set((s) => ({ messages: [...s.messages, message] }));
      return id;
    },

    updateMessage: (id, patch) =>
      set((s) => ({
        messages: s.messages.map((m) => (m.id === id ? { ...m, ...patch } : m)),
      })),

    removeMessage: (id) =>
      set((s) => ({ messages: s.messages.filter((m) => m.id !== id) })),

    resetSession: () =>
      set({
        messages: [],
        history: [],
        currentIndex: -1,
        selection: initialSelection,
        tool: "point",
        isBusy: false,
        busyMessage: "",
      }),

    pushAsset: (asset, info) =>
      set((s) => {
        // Truncate any "redo" tail when a new edit happens after undo.
        const trimmed = s.history.slice(0, s.currentIndex + 1);
        const entry: HistoryEntry = {
          id: genId(),
          asset,
          prompt: info?.prompt,
          intent: info?.intent,
          timestamp: Date.now(),
        };
        return {
          history: [...trimmed, entry],
          currentIndex: trimmed.length,
          selection: initialSelection,
        };
      }),

    goToIndex: (idx) => {
      const { history } = get();
      if (idx < 0 || idx >= history.length) return;
      set({ currentIndex: idx, selection: initialSelection });
    },

    undo: () => {
      const { currentIndex } = get();
      if (currentIndex > 0) {
        set({ currentIndex: currentIndex - 1, selection: initialSelection });
      }
    },

    redo: () => {
      const { currentIndex, history } = get();
      if (currentIndex < history.length - 1) {
        set({ currentIndex: currentIndex + 1, selection: initialSelection });
      }
    },

    canUndo: () => get().currentIndex > 0,
    canRedo: () => get().currentIndex < get().history.length - 1,

    setTool: (tool) =>
      set((s) => ({
        tool,
        // Switching to "none" clears any pending selection.
        selection: tool === "none" ? initialSelection : s.selection,
      })),

    clearSelection: () => set({ selection: initialSelection }),

    setSelectionMask: (mask, assetId) =>
      set((s) => ({ selection: { ...s.selection, mask, assetId } })),

    setSelectionPoints: (points) =>
      set((s) => ({ selection: { ...s.selection, points } })),

    setSelectionBox: (box) =>
      set((s) => ({ selection: { ...s.selection, box } })),

    setBusy: (busy, message = "") => set({ isBusy: busy, busyMessage: message }),
  })),
);

/** Convenience selector: the asset currently displayed (or null). */
export const useCurrentAsset = (): AssetRef | null => {
  return useStore((s) =>
    s.currentIndex >= 0 ? s.history[s.currentIndex].asset : null,
  );
};
