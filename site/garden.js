const holder = document.querySelector("#calendar");
const tooltip = document.querySelector("#tooltip");
const shell = document.querySelector(".calendar-shell");
const motion = document.querySelector("#motion");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let motionEnabled = !reduced.matches;
let days = [];

function setMotion() {
  const paused = !motionEnabled || document.hidden;
  holder.dataset.paused = String(paused);
  const svg = holder.querySelector("svg");
  if (svg) {
    if (paused) svg.pauseAnimations();
    else svg.unpauseAnimations();
  }
  motion.setAttribute("aria-pressed", String(motionEnabled));
  motion.textContent = motionEnabled ? "Animation on" : "Animation off";
}
motion.addEventListener("click", () => { motionEnabled = !motionEnabled; setMotion(); });
document.addEventListener("visibilitychange", setMotion);
reduced.addEventListener("change", () => { motionEnabled = !reduced.matches; setMotion(); });
setMotion();

function describe(day) {
  const count = Number(day.dataset.count);
  const date = new Date(day.dataset.date + "T12:00:00Z").toLocaleDateString("en-US", {
    timeZone: "UTC", year: "numeric", month: "long", day: "numeric",
  });
  return (count === 0 ? "No contributions" : count.toLocaleString("en-US") + (count === 1 ? " contribution" : " contributions")) + " on " + date;
}
function showDay(day) {
  tooltip.textContent = describe(day);
  tooltip.hidden = false;
  const cell = day.getBoundingClientRect();
  const frame = shell.getBoundingClientRect();
  const width = tooltip.offsetWidth;
  const desired = cell.left - frame.left + cell.width / 2;
  const x = Math.max(width / 2 + 8, Math.min(frame.width - width / 2 - 8, desired));
  tooltip.style.left = x + "px";
  tooltip.style.top = (cell.top - frame.top - 9) + "px";
}
function hideDay() { tooltip.hidden = true; }

async function mountCalendar() {
  const response = await fetch("./contributions.svg", { cache: "no-cache" });
  if (!response.ok) throw new Error("Calendar could not be loaded.");
  const parsed = new DOMParser().parseFromString(await response.text(), "image/svg+xml");
  const source = parsed.documentElement;
  if (parsed.querySelector("parsererror") || source.localName !== "svg") throw new Error("Invalid calendar.");
  // Only the generated, same-origin SVG is accepted. Never execute script-bearing SVG.
  if (parsed.querySelector("script, foreignObject") || [...parsed.querySelectorAll("*")].some(
    node => [...node.attributes].some(attribute => /^on/i.test(attribute.name))
  )) throw new Error("Unexpected active SVG content.");
  const svg = document.importNode(source, true);
  svg.setAttribute("role", "group");
  holder.replaceChildren(svg);
  setMotion();
  days = [...svg.querySelectorAll(".day")];
  days.forEach((day, index) => {
    day.setAttribute("role", "button");
    day.setAttribute("aria-label", describe(day));
    day.setAttribute("tabindex", index === days.length - 1 ? "0" : "-1");
    day.querySelector("title")?.remove();
    day.addEventListener("pointerenter", () => showDay(day));
    day.addEventListener("pointerleave", hideDay);
    day.addEventListener("focus", () => showDay(day));
    day.addEventListener("blur", hideDay);
    day.addEventListener("click", () => { day.focus(); showDay(day); });
    day.addEventListener("keydown", event => {
      const offsets = { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1 };
      let target = index;
      if (event.key in offsets) target = Math.max(0, Math.min(days.length - 1, index + offsets[event.key]));
      else if (event.key === "Home") target = 0;
      else if (event.key === "End") target = days.length - 1;
      else if (event.key === "Escape") { hideDay(); return; }
      else return;
      event.preventDefault();
      days.forEach(item => item.setAttribute("tabindex", "-1"));
      days[target].setAttribute("tabindex", "0");
      days[target].focus();
      days[target].scrollIntoView({ block: "nearest", inline: "nearest" });
    });
  });
  document.querySelector("#updated").textContent = "Public GitHub activity · Updated " +
    new Date(svg.dataset.updated).toLocaleString("en-GB", { timeZone: "Asia/Seoul", dateStyle: "medium", timeStyle: "short" }) + " KST";
  document.querySelector("#hint").textContent = innerWidth < 600
    ? "Scroll horizontally and tap a day to explore. Every square stays in place."
    : "Hover a day to explore. Use the arrow keys when the calendar is focused.";
  holder.addEventListener("scroll", hideDay, { passive: true });
}
mountCalendar().catch(() => {
  document.querySelector("#hint").textContent = "The animated image is available above. Reload to try individual day interaction again.";
  motion.disabled = true;
});
