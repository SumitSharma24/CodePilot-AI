import { useEffect, useId, useRef } from "react";
import { AlertTriangle } from "lucide-react";

/**
 * Accessible native modal confirmation dialog using <dialog> + showModal().
 * Follows Modern Web Guidance: no role="dialog"/aria-modal overrides,
 * autofocus on safe Cancel action, and light-dismiss fallback.
 */
export function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Delete",
  cancelLabel = "Cancel",
  onConfirm,
  onCancel,
}) {
  const dialogRef = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return undefined;

    const handleClose = () => {
      const value = dialog.returnValue;
      dialog.returnValue = "";
      if (value === "confirm") {
        onConfirm?.();
      } else {
        onCancel?.();
      }
    };

    dialog.addEventListener("close", handleClose);

    // Fallback light-dismiss for browsers lacking closedby="any"
    let cleanupLightDismiss = () => {};
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      const handleClick = (event) => {
        if (event.target !== dialog) return;
        const rect = dialog.getBoundingClientRect();
        const inside =
          rect.top <= event.clientY &&
          event.clientY <= rect.top + rect.height &&
          rect.left <= event.clientX &&
          event.clientX <= rect.left + rect.width;
        if (!inside) {
          dialog.close("cancel");
        }
      };
      dialog.addEventListener("click", handleClick);
      cleanupLightDismiss = () => dialog.removeEventListener("click", handleClick);
    }

    return () => {
      dialog.removeEventListener("close", handleClose);
      cleanupLightDismiss();
    };
  }, [onCancel, onConfirm]);

  return (
    <dialog ref={dialogRef} closedby="any" aria-labelledby={titleId}>
      <form method="dialog" className="p-6 space-y-4">
        <div className="flex items-start gap-3">
          <div className="p-2 rounded-lg bg-rose-500/15 text-rose-400 shrink-0">
            <AlertTriangle className="w-5 h-5" />
          </div>
          <div>
            <h1 id={titleId} className="text-base font-semibold">
              {title}
            </h1>
            <p className="mt-1 text-sm cp-text-muted">{message}</p>
          </div>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <button
            type="submit"
            value="cancel"
            autoFocus
            className="cp-btn-secondary px-3.5 py-2 rounded-lg text-sm font-medium cursor-pointer"
          >
            {cancelLabel}
          </button>
          <button
            type="submit"
            value="confirm"
            className="px-3.5 py-2 rounded-lg text-sm font-medium bg-rose-600 hover:bg-rose-500 text-white cursor-pointer"
          >
            {confirmLabel}
          </button>
        </div>
      </form>
    </dialog>
  );
}
