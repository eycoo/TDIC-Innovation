import init, { mount } from "./pkg/heijunka.js";
import "./scenes/scenes.js";

function placeTip(panel) {
  const rect = panel.previousElementSibling.getBoundingClientRect();
  const x = Math.min(
    rect.left,
    document.documentElement.clientWidth - panel.offsetWidth - 12,
  );
  const y =
    rect.bottom + 8 + panel.offsetHeight < innerHeight
      ? rect.bottom + 8
      : rect.top - panel.offsetHeight - 8;
  panel.style.left = `${Math.max(x, 12)}px`;
  panel.style.top = `${Math.max(y, 8)}px`;
}
document.addEventListener(
  "beforetoggle",
  (event) => {
    const panel = event.target;
    if (event.newState === "open" && panel.matches(".pop")) {
      requestAnimationFrame(() => {
        if (panel.isConnected) placeTip(panel);
      });
    }
  },
  true,
);
function followTip() {
  const panel = document.querySelector(".pop:popover-open");
  if (!panel) return;
  const bounds = panel.previousElementSibling.getBoundingClientRect();
  if (bounds.bottom <= 0 || bounds.top >= innerHeight) panel.hidePopover();
  else placeTip(panel);
}
window.addEventListener("resize", followTip);
window.addEventListener("scroll", followTip);

const planner = document.getElementById("planner");
try {
  await init();
  mount(planner);
} catch (error) {
  planner.textContent =
    "Perencana tidak dapat dimuat. Periksa dukungan WebAssembly lalu muat ulang halaman.";
  console.error(error);
}
