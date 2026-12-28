// Everything works without this. It asks before something is removed, shows that a slow button is working and searches.

document.addEventListener("submit", (event) => {
  const form = event.target;
  if (form.dataset.confirm && !window.confirm(form.dataset.confirm)) {
    event.preventDefault();
    return;
  }
  const button = event.submitter;
  // Later, since a button that is turned off is not sent with the form
  setTimeout(() => {
    form.querySelectorAll("button").forEach((other) => { other.disabled = true; });
    if (button && button.dataset.busy) button.textContent = button.dataset.busy;
  });
});

// The browser can show a page again as it was when it was left
window.addEventListener("pageshow", (event) => {
  if (event.persisted) window.location.reload();
});

document.addEventListener("input", (event) => {
  const list = event.target.dataset.filter && document.querySelector(event.target.dataset.filter);
  if (!list) return;
  const words = event.target.value.toLowerCase().split(/\s+/).filter(Boolean);
  list.querySelectorAll("table").forEach((table) => {
    const heading = table.parentElement.previousElementSibling;
    const rows = [...table.tBodies[0].rows];
    rows.forEach((row) => {
      const text = `${row.cells[0].textContent} ${heading.textContent}`.toLowerCase();
      row.hidden = !words.every((word) => text.includes(word));
    });
    table.parentElement.hidden = heading.hidden = rows.every((row) => row.hidden);
  });
});

// The scarf in the form of a team
document.addEventListener("input", (event) => {
  const { fill } = event.target.dataset;
  if (fill) document.querySelector(fill).setAttribute("fill", event.target.value);
});

const todos = document.querySelector(".todos");
if (todos) {
  document.addEventListener("click", (event) => { if (!todos.contains(event.target)) todos.open = false; });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") todos.open = false; });
}
