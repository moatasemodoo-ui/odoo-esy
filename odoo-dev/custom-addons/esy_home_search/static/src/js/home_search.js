/** @odoo-module **/
// Esy Home Search — type-to-search for the Apps page (HomeMenu) without a
// visible search box.
//
// The search input is visually hidden by CSS but stays in the DOM and
// focusable. The HomeMenu auto-focuses it when it opens, so typing filters
// the apps instantly. These listeners only keep it focused if the user
// clicks around the page:
// - clicking anywhere inside the home menu re-focuses the input;
// - pressing a printable key (or Backspace / Enter) while the menu is open
//   re-focuses the input, so the keystroke lands in it and filters the
//   apps. Focus changes made during keydown take effect before the browser
//   inserts the character (keydown fires before beforeinput/input).

function getSearchInput() {
    return document.querySelector(".o_tld_search");
}

function isHomeOpen() {
    return !!document.querySelector(".o_tld_home");
}

function isSearchKey(ev) {
    const isPrintable =
        ev.key && ev.key.length === 1 && !ev.ctrlKey && !ev.metaKey && !ev.altKey;
    return isPrintable || ev.key === "Backspace" || ev.key === "Enter";
}

document.addEventListener("click", (ev) => {
    if (!isHomeOpen()) {
        return;
    }
    const input = getSearchInput();
    if (input && ev.target.closest(".o_tld_home")) {
        input.focus();
    }
});

document.addEventListener("keydown", (ev) => {
    if (!isHomeOpen()) {
        return;
    }
    const input = getSearchInput();
    if (!input || document.activeElement === input) {
        return;
    }
    if (isSearchKey(ev)) {
        // Backspace must not trigger a browser-back navigation.
        if (ev.key === "Backspace") {
            ev.preventDefault();
        }
        input.focus();
    }
});
