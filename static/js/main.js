/* Presentation-layer behavior. Forms still submit without this file.
   The script adds the small-screen menu, delete confirmation, field
   messages, and the open-seat note on the registration form. */

(function () {
  const toggle = document.querySelector(".nav-toggle");
  const nav = document.querySelector("#site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      const open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  document.querySelectorAll(".flash-dismiss").forEach(function (button) {
    button.addEventListener("click", function () {
      const item = button.closest(".flash");
      if (item) item.remove();
    });
  });

  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.getAttribute("data-confirm"))) {
        event.preventDefault();
      }
    });
  });

  function messageFor(field) {
    if (field.validity.valueMissing) return "This field is required.";
    if (field.type === "email") return "Enter a valid email address.";
    if (field.validity.rangeUnderflow || field.validity.rangeOverflow) {
      return "Enter a capacity from 1 to 100000.";
    }
    return "Check this field.";
  }

  document.querySelectorAll("form").forEach(function (form) {
    form.querySelectorAll("input, select").forEach(function (field) {
      field.addEventListener("invalid", function (event) {
        const slot = field.parentElement.querySelector(".field-error");
        if (!slot) return;
        event.preventDefault();
        slot.textContent = messageFor(field);
      });
      field.addEventListener("input", function () {
        const slot = field.parentElement.querySelector(".field-error");
        if (slot && field.validity.valid) slot.textContent = "";
      });
    });
  });

  const eventSelect = document.querySelector("[data-availability]");
  const note = document.querySelector("[data-availability-note]");
  const statusSelect = document.querySelector("select[name='Status']");
  if (!eventSelect || !note) return;

  async function showSeats() {
    const eventId = eventSelect.value;
    if (!eventId) {
      note.textContent = "";
      return;
    }
    try {
      const response = await fetch("/api/events/" + eventId + "/availability");
      if (!response.ok) {
        note.textContent = "Seat count is unavailable right now.";
        return;
      }
      const data = await response.json();
      note.textContent = data.remaining + " of " + data.capacity + " confirmed seats are still open.";
      const confirmed = statusSelect && statusSelect.querySelector("option[value='Confirmed']");
      if (confirmed) confirmed.disabled = data.remaining <= 0;
      if (data.remaining <= 0 && statusSelect && statusSelect.value === "Confirmed") {
        statusSelect.value = "Waitlisted";
      }
    } catch (error) {
      note.textContent = "Seat count is unavailable right now.";
    }
  }

  eventSelect.addEventListener("change", showSeats);
  showSeats();
})();
