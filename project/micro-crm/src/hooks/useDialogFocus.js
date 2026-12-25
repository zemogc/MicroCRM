import { useEffect, useRef } from "react";

const FOCUSABLE = [
  "a[href]",
  "button:not([disabled])",
  'input:not([disabled]):not([type="hidden"])',
  "select:not([disabled])",
  "textarea:not([disabled])",
  '[tabindex]:not([tabindex="-1"])',
].join(",");

/**
 * Gestión de foco de un diálogo modal hecho a mano: al abrirse lleva el foco al
 * primer campo (o al propio diálogo si no hay campos o focusField es false), Tab y
 * Mayús+Tab no salen de él, Escape lo cierra y, al cerrarse, el foco vuelve al
 * control que lo abrió.
 *
 * Devuelve la ref que hay que poner en el contenedor del diálogo (con tabIndex -1).
 */
export default function useDialogFocus(open, onClose, { focusField = true } = {}) {
  const ref = useRef(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    const node = ref.current;
    if (!open || !node) return undefined;

    const previous = document.activeElement;
    const field = focusField && node.querySelector(
      "input:not([disabled]):not([type=hidden]), select:not([disabled]), textarea:not([disabled])"
    );
    (field || node).focus();

    const onKeyDown = (e) => {
      if (e.key === "Escape") {
        // Un diálogo dentro de otro se cierra solo él.
        e.stopPropagation();
        onCloseRef.current?.();
        return;
      }
      if (e.key !== "Tab") return;
      e.stopPropagation();
      const items = [...node.querySelectorAll(FOCUSABLE)];
      if (items.length === 0) {
        e.preventDefault();
        return;
      }
      const first = items[0];
      const last = items[items.length - 1];
      const active = document.activeElement;
      if (e.shiftKey && (active === first || active === node)) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      }
    };

    node.addEventListener("keydown", onKeyDown);
    return () => {
      node.removeEventListener("keydown", onKeyDown);
      if (previous instanceof HTMLElement && document.contains(previous)) previous.focus();
    };
  }, [open, focusField]);

  return ref;
}
