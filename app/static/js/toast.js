const TOAST_AUTO_DISMISS_MS = 7000;
const TOAST_CLOSE_ANIMATION_MS = 200;
export function bindToastBehavior(toast) {
    let dismissTimer;
    const dismiss = () => {
        if (toast.classList.contains("toast--closing"))
            return;
        toast.classList.add("toast--closing");
        setTimeout(() => {
            const container = toast.parentElement;
            toast.remove();
            if (container && container.children.length === 0) {
                container.remove();
            }
        }, TOAST_CLOSE_ANIMATION_MS);
    };
    const startTimer = () => {
        dismissTimer = setTimeout(dismiss, TOAST_AUTO_DISMISS_MS);
    };
    const clearTimer = () => {
        if (dismissTimer !== undefined) {
            clearTimeout(dismissTimer);
            dismissTimer = undefined;
        }
    };
    const closeBtn = toast.querySelector(".toast__close");
    if (closeBtn) {
        closeBtn.addEventListener("click", () => {
            clearTimer();
            dismiss();
        });
    }
    toast.addEventListener("mouseenter", clearTimer);
    toast.addEventListener("mouseleave", startTimer);
    startTimer();
}
export function showToast(text, level = "info") {
    let container = document.querySelector(".toast-container");
    if (!container) {
        container = document.createElement("div");
        container.className = "toast-container";
        container.setAttribute("aria-live", "polite");
        container.setAttribute("aria-atomic", "true");
        document.body.appendChild(container);
    }
    const toast = document.createElement("div");
    toast.className = `toast toast--${level}`;
    toast.setAttribute("role", "status");
    const paragraph = document.createElement("p");
    paragraph.className = "toast__text";
    paragraph.textContent = text;
    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "toast__close";
    closeBtn.setAttribute("aria-label", "Închide");
    closeBtn.innerHTML = "&times;";
    toast.appendChild(paragraph);
    toast.appendChild(closeBtn);
    container.appendChild(toast);
    bindToastBehavior(toast);
}
export function initToasts() {
    const serverToasts = document.querySelectorAll("[data-toast]");
    if (!serverToasts.length)
        return;
    serverToasts.forEach((serverToast) => {
        const toastMessage = serverToast.querySelector("[data-toast-text]")
            ?.textContent || "";
        const toastLevel = serverToast.getAttribute("data-toast-level") || "info";
        serverToast.remove();
        console.log(toastMessage, toastLevel);
        showToast(toastMessage, toastLevel);
    });
}
