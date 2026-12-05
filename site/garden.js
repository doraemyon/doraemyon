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
  const label = motionEnabled ? "Pause animation" : "Resume animation";
  motion.setAttribute("aria-pressed", String(motionEnabled));
  motion.setAttribute("aria-label", label);
  document.querySelector("#motion-label").textContent = label;
  document.querySelector("#motion-icon").setAttribute("d", motionEnabled
    ? "M4 3h2.5v10H4zm5.5 0H12v10H9.5z"
    : "M5 2.5v11l8-5.5z");
}
motion.addEventListener("click", () => { motionEnabled = !motionEnabled; setMotion(); });
document.addEventListener("visibilitychange", setMotion);
reduced.addEventListener("change", () => { motionEnabled = !reduced.matches; setMotion(); });
setMotion();

function readableDate(value, compact = false) {
  return new Date(value + "T12:00:00Z").toLocaleDateString("en-US", compact
    ? { timeZone: "UTC", month: "short", day: "numeric" }
    : { timeZone: "UTC", year: "numeric", month: "long", day: "numeric" });
}
function describe(day) {
  if (day.dataset.placeholder === "true") return "Activity not yet available for " + readableDate(day.dataset.date);
  const count = Number(day.dataset.count);
  const label = count === 0 ? "No contributions"
    : count.toLocaleString("en-US") + (count === 1 ? " contribution" : " contributions");
  return label + " on " + readableDate(day.dataset.date);
}
function showDay(day) {
  tooltip.textContent = describe(day);
  tooltip.hidden = false;
  const cell = day.getBoundingClientRect();
  const frame = shell.getBoundingClientRect();
  const width = tooltip.offsetWidth;
  const desired = cell.left - frame.left + cell.width / 2;
  tooltip.style.left = Math.max(width/2 + 8, Math.min(frame.width - width/2 - 8, desired)) + "px";
  tooltip.style.top = (cell.top - frame.top - 9) + "px";
}
function hideDay() { tooltip.hidden = true; }

function showSummary() {
  let active = 0, longest = 0, streak = 0, peak = null;
  for (const day of days) {
    if (day.dataset.placeholder === "true") continue;
    const count = Number(day.dataset.count);
    if (count > 0) { active++; streak++; longest = Math.max(longest, streak); }
    else streak = 0;
    if (peak === null || count > Number(peak.dataset.count)) peak = day;
  }
  document.querySelector("#active-days").textContent = active.toLocaleString("en-US");
  document.querySelector("#longest-streak").textContent = longest + (longest === 1 ? " day" : " days");
  document.querySelector("#peak-count").textContent = Number(peak?.dataset.count ?? 0).toLocaleString("en-US");
  document.querySelector("#peak-date").textContent = peak && Number(peak.dataset.count) > 0 ? readableDate(peak.dataset.date, true) : "";
}

async function mountCalendar() {
  const response = await fetch("./contributions.svg", { cache: "no-cache" });
  if (!response.ok) throw new Error("Calendar could not be loaded.");
  const parsed = new DOMParser().parseFromString(await response.text(), "image/svg+xml");
  const source = parsed.documentElement;
  if (parsed.querySelector("parsererror") || source.localName !== "svg") throw new Error("Invalid calendar.");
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
      if (event.key in offsets) target = Math.max(0, Math.min(days.length-1, index+offsets[event.key]));
      else if (event.key === "Home") target = 0;
      else if (event.key === "End") target = days.length-1;
      else if (event.key === "Escape") { hideDay(); return; }
      else return;
      event.preventDefault();
      days.forEach(item => item.setAttribute("tabindex", "-1"));
      days[target].setAttribute("tabindex", "0");
      days[target].focus();
      days[target].scrollIntoView({ block: "nearest", inline: "nearest" });
    });
  });
  showSummary();
  if (holder.scrollWidth > holder.clientWidth) holder.scrollLeft = holder.scrollWidth;
  document.querySelector("#updated").textContent = "Updated " +
    new Date(svg.dataset.updated).toLocaleString("en-GB", { timeZone: "Asia/Seoul", dateStyle: "medium", timeStyle: "short" }) + " KST";
  holder.addEventListener("scroll", hideDay, { passive: true });
}
mountCalendar().catch(() => {
  const status = document.querySelector("#status");
  status.hidden = false;
  status.textContent = "Day details are unavailable. The saved calendar is still shown above.";
  document.querySelector("#updated").textContent = "Saved calendar";
  motion.disabled = true;
});
