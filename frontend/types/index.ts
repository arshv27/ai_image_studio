/**
 * Shared types between frontend and backend (kept in sync manually).
 */

export type Intent = "generate" | "edit_local" | "edit_global" | "chat";

export interface AssetRef {
  id: string;
  url: string;
  width: number;
  height: number;
}

export interface TargetBox {
  x0: number;
  y0: number;
  x1: number;
  y1: number;
}

export interface Plan {
  intent: Intent;
  message: string;
  prompt: string | null;
  target_object: string | null;
  target_box: TargetBox | null;
  negative_prompt: string | null;
}

export interface SegmentPoint {
  x: number; // 0..1
  y: number; // 0..1
  positive: boolean;
}

export interface MaskBounds {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface MaskResult {
  mask: string;     // data URL — binary mask (white = selected)
  overlay: string;  // data URL — colored RGBA overlay for canvas
  bounds: MaskBounds | null;
  width: number;
  height: number;
}

/** Local-only state — what the canvas is currently selecting. */
export interface Selection {
  points: SegmentPoint[];
  box: TargetBox | null;
  mask: MaskResult | null;
}

export type MessageRole = "user" | "assistant";

export type MessageKind = "text" | "image" | "loading" | "error" | "system";

export interface Message {
  id: string;
  role: MessageRole;
  kind: MessageKind;
  content: string;
  imageUrl?: string;
  prompt?: string;            // the prompt actually sent to the model, if any
  timestamp: number;
}

/** One step in the editing timeline. */
export interface HistoryEntry {
  id: string;
  asset: AssetRef;
  prompt?: string;
  intent?: Intent;
  timestamp: number;
}
