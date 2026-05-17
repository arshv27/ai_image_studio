/**
 * Thin typed wrapper around the backend API.
 *
 * All image-bearing requests use `asset_id` (not base64) — the server stores
 * images and serves them at `/assets/{id}.png`, which the browser can stream
 * directly without going through our app code.
 */

import type {
  AssetRef,
  MaskResult,
  Plan,
  SegmentPoint,
  TargetBox,
} from "@/types";

const BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const apiUrl = (path: string) => `${BASE}${path}`;
export const assetUrl = (id: string) => `${BASE}/assets/${id}.png`;

async function jsonPost<TResp>(path: string, body: unknown): Promise<TResp> {
  const res = await fetch(apiUrl(path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data?.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new Error(detail || `${path} failed (${res.status})`);
  }
  return res.json() as Promise<TResp>;
}

/** Hydrate AssetRef with a fully-qualified URL the browser can fetch. */
function hydrate(asset: AssetRef): AssetRef {
  return { ...asset, url: asset.url.startsWith("http") ? asset.url : `${BASE}${asset.url}` };
}

export async function uploadImage(dataUrl: string): Promise<AssetRef> {
  const res = await jsonPost<AssetRef>("/api/upload", { image: dataUrl });
  return hydrate(res);
}

export async function uploadFile(file: File): Promise<AssetRef> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(apiUrl("/api/upload/file"), { method: "POST", body: fd });
  if (!res.ok) throw new Error(`upload failed (${res.status})`);
  return hydrate(await res.json());
}

export interface GenerateOpts {
  prompt: string;
  negative_prompt?: string;
  width?: number;
  height?: number;
}

export async function generate(opts: GenerateOpts): Promise<AssetRef> {
  const res = await jsonPost<AssetRef>("/api/generate", opts);
  return hydrate(res);
}

export interface SegmentOpts {
  asset_id: string;
  points?: SegmentPoint[];
  box?: TargetBox | null;
  target?: string | null;
}

export async function segment(opts: SegmentOpts): Promise<MaskResult> {
  return jsonPost<MaskResult>("/api/segment", {
    asset_id: opts.asset_id,
    points: opts.points ?? [],
    box: opts.box ?? null,
    target: opts.target ?? null,
  });
}

export interface InpaintOpts {
  asset_id: string;
  mask: string;
  prompt: string;
  negative_prompt?: string | null;
}

export async function inpaint(opts: InpaintOpts): Promise<AssetRef> {
  const res = await jsonPost<AssetRef>("/api/inpaint", opts);
  return hydrate(res);
}

export interface TransformOpts {
  asset_id: string;
  prompt: string;
  strength?: number;
  negative_prompt?: string | null;
}

export async function transform(opts: TransformOpts): Promise<AssetRef> {
  const res = await jsonPost<AssetRef>("/api/transform", opts);
  return hydrate(res);
}

export interface ChatOpts {
  message: string;
  asset_id?: string | null;
  history?: { role: string; content: string }[];
}

export async function chat(opts: ChatOpts): Promise<Plan> {
  return jsonPost<Plan>("/api/chat", {
    message: opts.message,
    asset_id: opts.asset_id ?? null,
    history: opts.history ?? [],
  });
}
