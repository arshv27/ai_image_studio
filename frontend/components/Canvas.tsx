"use client";

/**
 * Image canvas with zoom/pan, point selection, and box selection.
 *
 * Selection lifecycle:
 *   - Tool=point: click → add positive point (shift = negative) → re-segment.
 *   - Tool=box:   drag  → set bounding box                     → re-segment.
 *   - Tool=none:  pan only.
 *
 * The canvas is `position: absolute` filling its container; we draw the
 * image, the mask overlay, point markers, and the active box ourselves so
 * everything stays pixel-aligned across zoom levels.
 */
import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { useCurrentAsset, useStore } from "@/store/useStore";
import * as api from "@/lib/api";
import {
  View,
  fitView,
  imageToScreen,
  screenToImage,
  zoomView,
} from "@/lib/canvas-view";
import type { SegmentPoint, TargetBox } from "@/types";
import { clamp } from "@/lib/utils";

const POINT_RADIUS = 8;

function useImage(url: string | null) {
  const [img, setImg] = useState<HTMLImageElement | null>(null);
  useEffect(() => {
    if (!url) {
      setImg(null);
      return;
    }
    const el = new Image();
    el.crossOrigin = "anonymous";
    el.onload = () => setImg(el);
    el.onerror = () => setImg(null);
    el.src = url;
  }, [url]);
  return img;
}

export function Canvas() {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const asset = useCurrentAsset();
  const image = useImage(asset?.url ?? null);
  const tool = useStore((s) => s.tool);
  const selection = useStore((s) => s.selection);
  const setSelectionMask = useStore((s) => s.setSelectionMask);
  const setSelectionPoints = useStore((s) => s.setSelectionPoints);
  const setSelectionBox = useStore((s) => s.setSelectionBox);
  const setBusy = useStore((s) => s.setBusy);
  const isBusy = useStore((s) => s.isBusy);

  const [view, setView] = useState<View>({ scale: 1, offsetX: 0, offsetY: 0 });
  const [size, setSize] = useState({ w: 800, h: 600 });
  const overlayImg = useImage(selection.mask?.overlay ?? null);

  // Drag state (use refs to avoid re-renders during gesture)
  const dragRef = useRef<{
    kind: "pan" | "box";
    startScreen: { x: number; y: number };
    startImage?: { x: number; y: number };
    startView?: View;
    currentBox?: TargetBox;
  } | null>(null);
  const [activeBoxScreen, setActiveBoxScreen] = useState<TargetBox | null>(null);

  // --- Sizing & initial fit ---------------------------------------------
  useLayoutEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => {
      const rect = el.getBoundingClientRect();
      setSize({ w: rect.width, h: rect.height });
    });
    ro.observe(el);
    const rect = el.getBoundingClientRect();
    setSize({ w: rect.width, h: rect.height });
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    // Re-fit whenever the image or container changes.
    if (!image) return;
    setView(fitView(size.w, size.h, image.naturalWidth, image.naturalHeight));
  }, [image, size.w, size.h]);

  // --- Drawing ----------------------------------------------------------
  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const dpr = window.devicePixelRatio || 1;
    if (canvas.width !== size.w * dpr || canvas.height !== size.h * dpr) {
      canvas.width = size.w * dpr;
      canvas.height = size.h * dpr;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, size.w, size.h);

    if (!image) return;

    const w = image.naturalWidth * view.scale;
    const h = image.naturalHeight * view.scale;
    ctx.imageSmoothingEnabled = view.scale < 4;
    ctx.drawImage(image, view.offsetX, view.offsetY, w, h);

    // Mask overlay
    if (overlayImg) {
      ctx.globalAlpha = 0.85;
      ctx.drawImage(overlayImg, view.offsetX, view.offsetY, w, h);
      ctx.globalAlpha = 1;
    }

    // Active box (drag in progress, or committed box)
    const boxToDraw = activeBoxScreen ?? boxToScreen(selection.box, image, view);
    if (boxToDraw) {
      ctx.strokeStyle = "rgba(99,102,241,0.95)";
      ctx.fillStyle = "rgba(99,102,241,0.12)";
      ctx.lineWidth = 1.5;
      ctx.setLineDash([4, 3]);
      const { x0, y0, x1, y1 } = boxToDraw;
      ctx.fillRect(x0, y0, x1 - x0, y1 - y0);
      ctx.strokeRect(x0, y0, x1 - x0, y1 - y0);
      ctx.setLineDash([]);
    }

    // Points
    for (const p of selection.points) {
      const sx = p.x * image.naturalWidth * view.scale + view.offsetX;
      const sy = p.y * image.naturalHeight * view.scale + view.offsetY;
      ctx.beginPath();
      ctx.arc(sx, sy, POINT_RADIUS, 0, Math.PI * 2);
      ctx.fillStyle = p.positive ? "rgba(34,197,94,1)" : "rgba(239,68,68,1)";
      ctx.fill();
      ctx.strokeStyle = "rgba(255,255,255,0.95)";
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = "white";
      ctx.font = "bold 11px system-ui";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(p.positive ? "+" : "−", sx, sy + 0.5);
    }
  }, [image, view, size, overlayImg, selection, activeBoxScreen]);

  useEffect(() => draw(), [draw]);

  // --- Re-segment when points or box change -----------------------------
  const addMessage = useStore((s) => s.addMessage);
  useEffect(() => {
    if (!asset) return;
    if (selection.points.length === 0 && !selection.box) return;
    // Stale check: only segment for the currently-displayed asset.
    let cancelled = false;
    (async () => {
      try {
        setBusy(true, "Selecting…");
        const seg = await api.segment({
          asset_id: asset.id,
          points: selection.points,
          box: selection.box ?? undefined,
        });
        if (!cancelled) setSelectionMask(seg, asset.id);
      } catch (err) {
        if (cancelled) return;
        addMessage({
          role: "assistant",
          kind: "error",
          content: `Selection failed: ${
            err instanceof Error ? err.message : String(err)
          }`,
        });
      } finally {
        if (!cancelled) setBusy(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [asset, selection.points, selection.box, setSelectionMask, setBusy, addMessage]);

  // --- Pointer events ---------------------------------------------------
  const getLocalPoint = (e: { clientX: number; clientY: number }) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    return { x: e.clientX - rect.left, y: e.clientY - rect.top };
  };

  const onPointerDown = (e: React.PointerEvent<HTMLCanvasElement>) => {
    if (!image) return;
    canvasRef.current!.setPointerCapture(e.pointerId);
    const sp = getLocalPoint(e);

    // Alt or middle-click always pans, regardless of tool.
    const forcePan = e.button === 1 || e.altKey;

    if (forcePan || tool === "none") {
      dragRef.current = {
        kind: "pan",
        startScreen: sp,
        startView: { ...view },
      };
      return;
    }

    if (tool === "box") {
      dragRef.current = { kind: "box", startScreen: sp };
      setActiveBoxScreen({ x0: sp.x, y0: sp.y, x1: sp.x, y1: sp.y });
      return;
    }

    // tool === "point": start as a pan-or-click. onPointerUp decides which
    // based on how far the pointer moved.
    dragRef.current = {
      kind: "pan",
      startScreen: sp,
      startView: { ...view },
    };
  };

  const onPointerMove = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const drag = dragRef.current;
    if (!drag || !image) return;
    const sp = getLocalPoint(e);

    if (drag.kind === "pan") {
      const dx = sp.x - drag.startScreen.x;
      const dy = sp.y - drag.startScreen.y;
      setView({
        scale: drag.startView!.scale,
        offsetX: drag.startView!.offsetX + dx,
        offsetY: drag.startView!.offsetY + dy,
      });
      return;
    }

    if (drag.kind === "box") {
      setActiveBoxScreen({
        x0: Math.min(drag.startScreen.x, sp.x),
        y0: Math.min(drag.startScreen.y, sp.y),
        x1: Math.max(drag.startScreen.x, sp.x),
        y1: Math.max(drag.startScreen.y, sp.y),
      });
    }
  };

  const onPointerUp = (e: React.PointerEvent<HTMLCanvasElement>) => {
    const drag = dragRef.current;
    dragRef.current = null;

    if (!image) return;
    const sp = getLocalPoint(e);

    if (!drag) return;

    if (drag.kind === "pan") {
      // If we barely moved, treat it as a click → add a selection point
      const dx = sp.x - drag.startScreen.x;
      const dy = sp.y - drag.startScreen.y;
      if (Math.hypot(dx, dy) < 4 && tool === "point") {
        addPointAtScreen(sp.x, sp.y, !e.shiftKey);
      }
      return;
    }

    if (drag.kind === "box") {
      const box = activeBoxScreen;
      setActiveBoxScreen(null);
      if (!box) return;
      const w = box.x1 - box.x0;
      const h = box.y1 - box.y0;
      if (w < 8 || h < 8) return;
      const ip0 = screenToImage(view, box.x0, box.y0);
      const ip1 = screenToImage(view, box.x1, box.y1);
      const nx0 = clamp(ip0.x / image.naturalWidth, 0, 1);
      const ny0 = clamp(ip0.y / image.naturalHeight, 0, 1);
      const nx1 = clamp(ip1.x / image.naturalWidth, 0, 1);
      const ny1 = clamp(ip1.y / image.naturalHeight, 0, 1);
      setSelectionBox({ x0: nx0, y0: ny0, x1: nx1, y1: ny1 });
      setSelectionPoints([]);
    }
  };

  const addPointAtScreen = (sx: number, sy: number, positive: boolean) => {
    if (!image) return;
    const ip = screenToImage(view, sx, sy);
    const nx = ip.x / image.naturalWidth;
    const ny = ip.y / image.naturalHeight;
    if (nx < 0 || nx > 1 || ny < 0 || ny > 1) return;
    const newPoint: SegmentPoint = { x: nx, y: ny, positive };
    setSelectionPoints([...selection.points, newPoint]);
    setSelectionBox(null);
  };

  const onWheel = (e: React.WheelEvent<HTMLCanvasElement>) => {
    if (!image) return;
    e.preventDefault();
    const sp = getLocalPoint(e);
    const factor = Math.pow(1.0015, -e.deltaY);
    setView((v) => zoomView(v, sp.x, sp.y, factor));
  };

  // Disable context menu so right-click → remove last point feels natural
  const onContextMenu = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!image || tool !== "point") return;
    e.preventDefault();
    if (selection.points.length > 0) {
      setSelectionPoints(selection.points.slice(0, -1));
    }
  };

  const cursor = useMemo(() => {
    if (!image) return "default";
    if (isBusy) return "wait";
    if (tool === "box") return "crosshair";
    if (tool === "point") return "crosshair";
    return "grab";
  }, [image, isBusy, tool]);

  return (
    <div
      ref={containerRef}
      className="relative w-full h-full canvas-container overflow-hidden select-none"
    >
      {asset ? (
        <canvas
          ref={canvasRef}
          onPointerDown={onPointerDown}
          onPointerMove={onPointerMove}
          onPointerUp={onPointerUp}
          onPointerCancel={onPointerUp}
          onWheel={onWheel}
          onContextMenu={onContextMenu}
          style={{
            width: `${size.w}px`,
            height: `${size.h}px`,
            cursor,
            touchAction: "none",
          }}
        />
      ) : (
        <EmptyCanvasHint />
      )}
    </div>
  );
}

function boxToScreen(
  box: TargetBox | null,
  image: HTMLImageElement,
  view: View,
): { x0: number; y0: number; x1: number; y1: number } | null {
  if (!box) return null;
  const p0 = imageToScreen(view, box.x0 * image.naturalWidth, box.y0 * image.naturalHeight);
  const p1 = imageToScreen(view, box.x1 * image.naturalWidth, box.y1 * image.naturalHeight);
  return { x0: p0.x, y0: p0.y, x1: p1.x, y1: p1.y };
}

function EmptyCanvasHint() {
  return (
    <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
      <div className="text-center px-8 max-w-md">
        <div className="w-20 h-20 mx-auto mb-4 rounded-2xl bg-studio-surface border border-dashed border-studio-border flex items-center justify-center">
          <span className="text-3xl text-studio-text-muted">✦</span>
        </div>
        <h3 className="text-lg font-medium text-studio-text mb-1">
          Your canvas is empty
        </h3>
        <p className="text-sm text-studio-text-muted">
          Describe an image in chat to generate one, or drag an image file in to start editing.
        </p>
      </div>
    </div>
  );
}
