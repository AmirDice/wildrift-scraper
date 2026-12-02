import { reportClientError } from "@/lib/client-errors";

/**
 * Uncaught browser errors and unhandled promise rejections go to Sentry
 * (lib/client-errors.ts loads the SDK only when one happens). Errors React
 * catches in a boundary are reported by app/global-error.tsx.
 *
 * Only errors from this site's own scripts: a cross-origin script (ads,
 * extensions) reports a bare "Script error." with no stack, which is noise.
 */
/**
 * Page translation (Chrome's "Translate this page", Google Translate) and some
 * extensions wrap text in <font> tags, moving nodes React created. React then
 * calls removeChild/insertBefore on a parent that no longer holds the node,
 * the DOM throws NotFoundError, and the whole page falls to the error screen:
 * the most common crash on the site in Dec 2026, nearly all Chrome on Android.
 * The known workaround (facebook/react#11538): when the node has already been
 * moved, skip the call instead of throwing. React's own tree is unaffected.
 */
try {
  const proto = Node.prototype;
  const removeChild = proto.removeChild;
  proto.removeChild = function <T extends Node>(this: Node, child: T): T {
    if (child.parentNode !== this) return child;
    return removeChild.call(this, child) as T;
  };
  const insertBefore = proto.insertBefore;
  proto.insertBefore = function <T extends Node>(this: Node, node: T, ref: Node | null): T {
    if (ref && ref.parentNode !== this) return node;
    return insertBefore.call(this, node, ref) as T;
  };
} catch {
  // Never let the workaround itself break the page.
}

try {
  window.addEventListener("error", (event) => {
    if (!event.error) return;
    if (event.filename && !event.filename.startsWith(window.location.origin)) return;
    reportClientError(event.error, { kind: "uncaught" });
  });
  window.addEventListener("unhandledrejection", (event) => {
    // Our code rejects with Error objects. A rejection that is not one (a
    // string, or an Error from another frame or an injected script) has no
    // stack to act on and has only ever been browser noise ("Error: Na").
    if (!(event.reason instanceof Error)) return;
    reportClientError(event.reason, { kind: "unhandledrejection" });
  });
} catch {
  // Monitoring must never break the page.
}
