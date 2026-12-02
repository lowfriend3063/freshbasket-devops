/**
 * FreshBasket client-side enhancements:
 * 1. Accessible form validation sync (:user-invalid + aria-invalid + live announcer)
 * 2. Password visibility toggle
 * 3. Progressive enhancement AJAX "Add to Basket"
 * 4. Native <dialog> confirmation for admin product deletion
 */
document.addEventListener("DOMContentLoaded", () => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.getAttribute("content") : "";

  // --- 1. Toast helper ---
  const toastRegion = document.getElementById("toast-region");
  const showToast = (message) => {
    if (!toastRegion) return;
    const toast = document.createElement("div");
    toast.className = "toast";
    toast.textContent = message;
    toastRegion.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
  };

  // --- 2. Accessible :user-invalid + ARIA sync ---
  const linkError = (el, shown) => {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const ids = (el.getAttribute("aria-describedby") || "")
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) ids.push(errorId);
    if (ids.length) el.setAttribute("aria-describedby", ids.join(" "));
    else el.removeAttribute("aria-describedby");
  };

  const syncAria = (el) => {
    if (!el.matches?.("input, select, textarea")) return;
    let isInvalid = false;
    if (CSS.supports("selector(:user-invalid)")) {
      isInvalid = el.matches(":user-invalid");
    } else {
      isInvalid = el.classList.contains("user-invalid-fallback");
    }
    el.setAttribute("aria-invalid", isInvalid ? "true" : "false");
    linkError(el, isInvalid);
  };

  document.querySelectorAll("input, select, textarea").forEach((el) => {
    el.setAttribute("aria-invalid", "false");
  });

  document.addEventListener("blur", (e) => syncAria(e.target), true);
  document.addEventListener("input", (e) => {
    if (e.target.hasAttribute("aria-invalid")) syncAria(e.target);
  });
  document.addEventListener(
    "invalid",
    (e) => {
      if (!CSS.supports("selector(:user-invalid)")) {
        e.target.classList.add("user-invalid-fallback");
      }
      syncAria(e.target);
    },
    true
  );

  // --- 3. Password visibility toggle ---
  document.querySelectorAll(".toggle-password").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.target);
      if (!target) return;
      const showing = target.type === "text";
      target.type = showing ? "password" : "text";
      btn.setAttribute("aria-pressed", String(!showing));
      btn.textContent = showing ? "Show" : "Hide";
      btn.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    });
  });

  // --- 4. Progressive Enhancement: Add to Basket via fetch ---
  const cartBadge = document.getElementById("nav-cart-count");
  document.querySelectorAll(".add-cart-form").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const submitBtn = form.querySelector('button[type="submit"]');
      if (submitBtn) submitBtn.disabled = true;

      try {
        const res = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-Requested-With": "fetch",
            "X-CSRF-Token": csrfToken,
          },
          body: new FormData(form),
        });

        const data = await res.json();
        if (res.status === 401 && data.redirect) {
          window.location.href = data.redirect;
          return;
        }
        if (data.ok) {
          if (cartBadge) cartBadge.textContent = data.cart_count;
          showToast(data.message);
        } else {
          showToast(data.message || "Could not add item.");
        }
      } catch {
        form.submit();
      } finally {
        if (submitBtn) submitBtn.disabled = false;
      }
    });
  });

  // --- 5. Admin delete confirmation with native <dialog> ---
  const dialog = document.getElementById("confirm-delete-dialog");
  const dialogMsg = document.getElementById("dialog-message");
  const cancelBtn = document.getElementById("dialog-cancel");
  const confirmBtn = document.getElementById("dialog-confirm");
  let pendingDeleteForm = null;

  if (dialog && typeof dialog.showModal === "function") {
    document.querySelectorAll(".delete-product-form").forEach((form) => {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        pendingDeleteForm = form;
        const name = form.dataset.productName || "this item";
        if (dialogMsg) {
          dialogMsg.textContent = `Are you sure you want to delete "${name}" from the catalog?`;
        }
        dialog.showModal();
      });
    });

    cancelBtn?.addEventListener("click", () => {
      pendingDeleteForm = null;
      dialog.close();
    });

    confirmBtn?.addEventListener("click", () => {
      if (pendingDeleteForm) {
        const toSubmit = pendingDeleteForm;
        pendingDeleteForm = null;
        dialog.close();
        toSubmit.submit();
      }
    });
  }
});
