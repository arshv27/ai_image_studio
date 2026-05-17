/**
 * High-level "what should happen after a chat message" logic.
 *
 * The chat endpoint returns a Plan; this module turns the plan into the
 * appropriate model call (generate / segment+inpaint / transform / nothing).
 * Lives outside React so it can be unit-tested and reused.
 */
import * as api from "@/lib/api";
import { useStore } from "@/store/useStore";
import type { AssetRef, Plan } from "@/types";

interface RunOpts {
  message: string;
}

/** Run a user chat turn end-to-end. Returns the final assistant message text. */
export async function runChatTurn({ message }: RunOpts): Promise<void> {
  const store = useStore.getState();
  const {
    addMessage,
    updateMessage,
    pushAsset,
    setBusy,
    selection,
  } = store;
  const currentAsset =
    store.currentIndex >= 0 ? store.history[store.currentIndex].asset : null;

  // 1. Echo user message + create a placeholder assistant message.
  addMessage({ role: "user", kind: "text", content: message });
  const placeholderId = addMessage({
    role: "assistant",
    kind: "loading",
    content: "",
  });

  const history = store.messages
    .slice(-10)
    .map((m) => ({ role: m.role, content: m.content }));

  try {
    setBusy(true, "Thinking…");
    const plan = await api.chat({
      message,
      asset_id: currentAsset?.id ?? null,
      history,
    });

    // If the user has hand-crafted a selection, they've already told us where
    // to edit. Override whatever the LLM picked.
    const hasUserSelection = Boolean(
      selection.mask || selection.points.length > 0 || selection.box,
    );
    if (
      hasUserSelection &&
      currentAsset &&
      plan.intent !== "edit_local" &&
      plan.intent !== "chat"
    ) {
      plan.intent = "edit_local";
    }

    updateMessage(placeholderId, {
      kind: "text",
      content: plan.message,
      prompt: plan.prompt ?? undefined,
    });

    switch (plan.intent) {
      case "chat":
        break;
      case "generate":
        await doGenerate(plan, placeholderId);
        break;
      case "edit_global":
        if (!currentAsset) {
          updateMessage(placeholderId, {
            kind: "text",
            content:
              "I'll need an image first. Try describing one to generate, or upload one.",
          });
          break;
        }
        await doTransform(plan, currentAsset, placeholderId);
        break;
      case "edit_local":
        if (!currentAsset) {
          updateMessage(placeholderId, {
            kind: "text",
            content:
              "No image to edit yet. Generate or upload one first.",
          });
          break;
        }
        await doLocalEdit(plan, currentAsset, placeholderId, selection);
        break;
    }
  } catch (err) {
    updateMessage(placeholderId, {
      kind: "error",
      content: err instanceof Error ? err.message : "Something went wrong.",
    });
  } finally {
    setBusy(false);
  }
}

async function doGenerate(plan: Plan, msgId: string) {
  const { setBusy, pushAsset, updateMessage } = useStore.getState();
  if (!plan.prompt) {
    updateMessage(msgId, {
      kind: "error",
      content: "I couldn't form an image prompt — try rephrasing.",
    });
    return;
  }
  setBusy(true, "Generating image…");
  const asset = await api.generate({
    prompt: plan.prompt,
    negative_prompt: plan.negative_prompt ?? undefined,
  });
  pushAsset(asset, { prompt: plan.prompt, intent: "generate" });
}

async function doTransform(plan: Plan, current: AssetRef, msgId: string) {
  const { setBusy, pushAsset, updateMessage } = useStore.getState();
  if (!plan.prompt) {
    updateMessage(msgId, {
      kind: "error",
      content: "I couldn't form an edit prompt — try rephrasing.",
    });
    return;
  }
  setBusy(true, "Applying global edit…");
  const asset = await api.transform({
    asset_id: current.id,
    prompt: plan.prompt,
    negative_prompt: plan.negative_prompt ?? undefined,
  });
  pushAsset(asset, { prompt: plan.prompt, intent: "edit_global" });
}

async function doLocalEdit(
  plan: Plan,
  current: AssetRef,
  msgId: string,
  selection: ReturnType<typeof useStore.getState>["selection"],
) {
  const { setBusy, pushAsset, updateMessage, clearSelection } = useStore.getState();
  if (!plan.prompt) {
    updateMessage(msgId, {
      kind: "error",
      content: "I couldn't form an edit prompt — try rephrasing.",
    });
    return;
  }

  // Pick a mask, in priority order:
  //   1. Selection mask the user already saw on the canvas.
  //   2. Selection points / box the user drew but whose mask hasn't returned.
  //   3. LLM-provided target_box.
  //   4. LLM-provided target_object → text-located.
  let maskDataUrl = selection.mask?.mask ?? null;

  if (!maskDataUrl && (selection.points.length > 0 || selection.box)) {
    setBusy(true, "Selecting…");
    const seg = await api.segment({
      asset_id: current.id,
      points: selection.points,
      box: selection.box ?? undefined,
    });
    maskDataUrl = seg.mask;
  }

  if (!maskDataUrl) {
    setBusy(true, "Finding target…");
    const seg = await api.segment({
      asset_id: current.id,
      box: plan.target_box ?? undefined,
      target: plan.target_box ? undefined : (plan.target_object ?? undefined),
    });
    maskDataUrl = seg.mask;
  }

  setBusy(true, "Inpainting…");
  const asset = await api.inpaint({
    asset_id: current.id,
    mask: maskDataUrl,
    prompt: plan.prompt,
    negative_prompt: plan.negative_prompt ?? undefined,
  });
  pushAsset(asset, { prompt: plan.prompt, intent: "edit_local" });
  clearSelection();
}

/* ----------------------------- Side actions ----------------------------- */

export async function uploadAndUse(file: File): Promise<void> {
  const { addMessage, pushAsset, setBusy } = useStore.getState();
  addMessage({
    role: "user",
    kind: "image",
    content: "Uploaded an image",
  });
  try {
    setBusy(true, "Uploading…");
    const asset = await api.uploadFile(file);
    pushAsset(asset, { intent: undefined });
    addMessage({
      role: "assistant",
      kind: "text",
      content:
        "Loaded. Click on what you want to change (or drag a box), then describe the edit in chat.",
    });
  } catch (err) {
    addMessage({
      role: "assistant",
      kind: "error",
      content: err instanceof Error ? err.message : "Upload failed.",
    });
  } finally {
    setBusy(false);
  }
}
