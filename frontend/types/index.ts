export type MessageRole = "user" | "assistant" | "system";

export type MessageType = "text" | "image" | "loading" | "error";

export interface Message {
  id: string;
  role: MessageRole;
  type: MessageType;
  content: string;
  imageUrl?: string;
  enhancedPrompt?: string;
  timestamp: Date;
}

export interface HistoryItem {
  id: string;
  imageUrl: string;
  prompt?: string;
  timestamp: Date;
}

export interface MaskData {
  imageData: string;
  bounds: {
    x: number;
    y: number;
    width: number;
    height: number;
  };
}

export interface ClickCoordinates {
  x: number;
  y: number;
  normalizedX: number;
  normalizedY: number;
}

export type Intent = "generate" | "global_edit" | "local_edit" | "chat" | "unknown";

export interface IntentResponse {
  intent: Intent;
  rawPrompt: string;
  enhancedPrompt?: string;
  targetObject?: string;
}

export interface ImageDimensions {
  width: number;
  height: number;
  originalWidth: number;
  originalHeight: number;
}

export interface AppState {
  messages: Message[];
  currentImage: string | null;
  currentImageDimensions: ImageDimensions | null;
  history: HistoryItem[];
  activeMask: MaskData | null;
  isLoading: boolean;
  error: string | null;

  addMessage: (message: Omit<Message, "id" | "timestamp">) => void;
  updateMessage: (id: string, updates: Partial<Message>) => void;
  removeMessage: (id: string) => void;
  setCurrentImage: (imageUrl: string | null, dimensions?: ImageDimensions) => void;
  addToHistory: (imageUrl: string, prompt?: string) => void;
  setHistoryImage: (id: string) => void;
  setActiveMask: (mask: MaskData | null) => void;
  setLoading: (loading: boolean) => void;
  setError: (error: string | null) => void;
  clearChat: () => void;
}
