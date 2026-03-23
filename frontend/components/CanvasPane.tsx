"use client";

import { useRef, useState, useEffect, useCallback } from "react";
import { useStore } from "@/store/useStore";
import { MousePointer2, ZoomIn, ZoomOut, RotateCcw, Download } from "lucide-react";
import { clsx } from "clsx";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export function CanvasPane() {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [zoom, setZoom] = useState(1);
  const [isHovering, setIsHovering] = useState(false);
  const [cursorPos, setCursorPos] = useState<{ x: number; y: number } | null>(null);

  const {
    currentImage,
    activeMask,
    setActiveMask,
    addMessage,
    setLoading,
  } = useStore();

  const drawCanvas = useCallback(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (currentImage) {
      const img = new Image();
      img.crossOrigin = "anonymous";
      img.onload = () => {
        const container = containerRef.current;
        if (!container) return;

        const containerWidth = container.clientWidth - 48;
        const containerHeight = container.clientHeight - 48;

        const scale = Math.min(
          containerWidth / img.width,
          containerHeight / img.height,
          1
        ) * zoom;

        const displayWidth = img.width * scale;
        const displayHeight = img.height * scale;

        canvas.width = displayWidth;
        canvas.height = displayHeight;

        ctx.drawImage(img, 0, 0, displayWidth, displayHeight);

        if (activeMask?.imageData) {
          const maskImg = new Image();
          maskImg.onload = () => {
            ctx.globalAlpha = 0.5;
            ctx.drawImage(maskImg, 0, 0, displayWidth, displayHeight);
            ctx.globalAlpha = 1;
          };
          maskImg.src = activeMask.imageData;
        }
      };
      img.src = currentImage;
    }
  }, [currentImage, activeMask, zoom]);

  useEffect(() => {
    drawCanvas();
  }, [drawCanvas]);

  useEffect(() => {
    const handleResize = () => drawCanvas();
    window.addEventListener("resize", handleResize);
    return () => window.removeEventListener("resize", handleResize);
  }, [drawCanvas]);

  const handleCanvasClick = async (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!currentImage || !canvasRef.current) return;

    const canvas = canvasRef.current;
    const rect = canvas.getBoundingClientRect();
    
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;

    const normalizedX = x / canvas.width;
    const normalizedY = y / canvas.height;

    setLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/api/segment`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          image: currentImage,
          clickX: normalizedX,
          clickY: normalizedY,
        }),
      });

      if (!response.ok) {
        throw new Error("Failed to generate mask");
      }

      const data = await response.json();
      setActiveMask({
        imageData: data.mask,
        bounds: data.bounds,
      });

      addMessage({
        role: "assistant",
        type: "text",
        content:
          "I've selected that area. What would you like to do with it? You can describe any changes you'd like to make.",
      });
    } catch (error) {
      addMessage({
        role: "assistant",
        type: "error",
        content:
          error instanceof Error
            ? error.message
            : "Failed to select the area. Please try again.",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!canvasRef.current) return;
    const rect = canvasRef.current.getBoundingClientRect();
    setCursorPos({
      x: e.clientX - rect.left,
      y: e.clientY - rect.top,
    });
  };

  const handleZoomIn = () => setZoom((z) => Math.min(z + 0.25, 3));
  const handleZoomOut = () => setZoom((z) => Math.max(z - 0.25, 0.25));
  const handleResetZoom = () => setZoom(1);

  const handleDownload = () => {
    if (!currentImage) return;
    const link = document.createElement("a");
    link.href = currentImage;
    link.download = `ai-image-studio-${Date.now()}.png`;
    link.click();
  };

  return (
    <div
      ref={containerRef}
      className="relative w-full h-full flex items-center justify-center canvas-container overflow-hidden"
    >
      {currentImage ? (
        <>
          {/* Canvas */}
          <div
            className="relative"
            onMouseEnter={() => setIsHovering(true)}
            onMouseLeave={() => {
              setIsHovering(false);
              setCursorPos(null);
            }}
          >
            <canvas
              ref={canvasRef}
              onClick={handleCanvasClick}
              onMouseMove={handleMouseMove}
              className="rounded-lg shadow-2xl cursor-crosshair"
              style={{
                boxShadow: "0 25px 50px -12px rgba(0, 0, 0, 0.5)",
              }}
            />

            {/* Click indicator */}
            {isHovering && cursorPos && (
              <div
                className="pointer-events-none absolute w-6 h-6 -translate-x-1/2 -translate-y-1/2 border-2 border-studio-accent rounded-full opacity-50"
                style={{
                  left: cursorPos.x,
                  top: cursorPos.y,
                }}
              />
            )}
          </div>

          {/* Toolbar */}
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 flex items-center gap-1 px-2 py-1.5 bg-studio-surface/90 backdrop-blur-sm rounded-xl border border-studio-border shadow-lg">
            <button
              onClick={handleZoomOut}
              className="p-2 text-studio-text-muted hover:text-studio-text hover:bg-studio-border rounded-lg transition-colors"
              title="Zoom out"
            >
              <ZoomOut className="w-4 h-4" />
            </button>
            <span className="px-2 text-xs text-studio-text-muted min-w-[3rem] text-center">
              {Math.round(zoom * 100)}%
            </span>
            <button
              onClick={handleZoomIn}
              className="p-2 text-studio-text-muted hover:text-studio-text hover:bg-studio-border rounded-lg transition-colors"
              title="Zoom in"
            >
              <ZoomIn className="w-4 h-4" />
            </button>
            <div className="w-px h-4 bg-studio-border mx-1" />
            <button
              onClick={handleResetZoom}
              className="p-2 text-studio-text-muted hover:text-studio-text hover:bg-studio-border rounded-lg transition-colors"
              title="Reset zoom"
            >
              <RotateCcw className="w-4 h-4" />
            </button>
            <button
              onClick={handleDownload}
              className="p-2 text-studio-text-muted hover:text-studio-text hover:bg-studio-border rounded-lg transition-colors"
              title="Download image"
            >
              <Download className="w-4 h-4" />
            </button>
          </div>

          {/* Selection hint */}
          {!activeMask && isHovering && (
            <div className="absolute top-4 left-1/2 -translate-x-1/2 px-3 py-1.5 bg-studio-surface/90 backdrop-blur-sm rounded-full text-xs text-studio-text-muted border border-studio-border">
              <span className="flex items-center gap-1.5">
                <MousePointer2 className="w-3 h-3" />
                Click to select an area
              </span>
            </div>
          )}

          {/* Active mask indicator */}
          {activeMask && (
            <div className="absolute top-4 left-1/2 -translate-x-1/2 px-3 py-1.5 bg-studio-accent/20 backdrop-blur-sm rounded-full text-xs text-studio-accent border border-studio-accent/30">
              Area selected - describe your changes in chat
            </div>
          )}
        </>
      ) : (
        /* Empty state */
        <div className="text-center px-8">
          <div className="w-24 h-24 mx-auto mb-4 rounded-2xl bg-studio-surface border-2 border-dashed border-studio-border flex items-center justify-center">
            <MousePointer2 className="w-10 h-10 text-studio-text-muted" />
          </div>
          <h3 className="text-lg font-medium text-studio-text mb-2">
            Your canvas awaits
          </h3>
          <p className="text-sm text-studio-text-muted max-w-sm">
            Generate an image by describing it in the chat, or upload an existing
            image to start editing.
          </p>
        </div>
      )}
    </div>
  );
}
