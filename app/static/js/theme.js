const THEME_STORAGE_KEY = "pc_world_theme";
function isTheme(value) {
    return value === "light" || value === "dark";
}
export function loadTheme() {
    const savedTheme = localStorage.getItem(THEME_STORAGE_KEY);
    if (isTheme(savedTheme)) {
        document.documentElement.setAttribute("data-theme", savedTheme);
        return;
    }
    const prefersDark = matchMedia("(prefers-color-scheme: dark)").matches;
    if (prefersDark) {
        document.documentElement.setAttribute("data-theme", "dark");
    }
}
export function getEffectiveTheme() {
    const currentAttr = document.documentElement.getAttribute("data-theme");
    if (isTheme(currentAttr)) {
        return currentAttr;
    }
    return matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}
export function addThemeEventListeners() {
    const toggleBtns = document.querySelectorAll("[data-theme-toggle]");
    if (!toggleBtns.length)
        return;
    toggleBtns.forEach((btn) => {
        btn.addEventListener("click", () => {
            const currentTheme = getEffectiveTheme();
            const next = currentTheme === "dark" ? "light" : "dark";
            document.documentElement.setAttribute("data-theme", next);
            localStorage.setItem(THEME_STORAGE_KEY, next);
        });
    });
}
export function initTheme() {
    loadTheme();
    addThemeEventListeners();
}
