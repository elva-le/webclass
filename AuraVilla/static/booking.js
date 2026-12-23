const form = document.getElementById("booking");
const { check_in: arrival, check_out: departure, room, phone } = form.elements;
const hint = document.getElementById("hint");
let revision = 0;

function message(text, warning = false) {
  hint.textContent = text;
  hint.hidden = !text;
  hint.classList.toggle("error", warning);
}

// Work with calendar dates at UTC midnight so browser time zones never shift the day.
function plusDays(value, days) {
  const date = new Date(value + "T00:00:00Z");
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function limits() {
  if (!arrival.value || arrival.value < arrival.min || arrival.value.length !== 10) return;
  departure.min = plusDays(arrival.value, 1);
  departure.max = plusDays(arrival.value, 30);
}

async function updateRooms() {
  const current = ++revision;
  limits();
  if (!arrival.validity.valid || !departure.validity.valid) {
    message("退房須晚於入住日期，住宿期間為 1 至 30 晚。", true);
    return;
  }
  const query = new URLSearchParams({ check_in: arrival.value, check_out: departure.value });
  try {
    const response = await fetch("/availability?" + query);
    const data = await response.json();
    if (current !== revision) return;
    if (!response.ok) throw new Error();
    const previous = room.value;
    const busy = new Set(data.busy);
    for (const option of room.options) {
      if (!option.value) continue;
      option.disabled = busy.has(option.value);
      option.textContent = option.dataset.name + (option.disabled ? "（已預訂）" : "");
    }
    if (![...room.options].some(o => o.value && !o.disabled)) {
      room.value = "";
      message("這段期間已客滿，請改選其他日期。", true);
    } else if (busy.has(previous)) {
      room.value = "";
      message("原選客房在這段期間已被預訂，請重新選擇。", true);
    } else {
      message("");
    }
  } catch {
    if (current !== revision) return;
    for (const option of room.options) {
      option.disabled = false;
      if (option.value) option.textContent = option.dataset.name;
    }
    message("暫時無法查詢空房，送出時會再確認。", true);
  }
}

arrival.addEventListener("change", () => {
  limits();
  if (arrival.validity.valid && (!departure.value || departure.value < departure.min ||
      departure.value > departure.max)) departure.value = departure.min;
  updateRooms();
});
departure.addEventListener("change", updateRooms);
room.addEventListener("change", () => message(""));
phone.addEventListener("input", () => phone.setCustomValidity(""));
form.addEventListener("submit", event => {
  const digits = phone.value.replace(/\D/g, "").length;
  if (!/^\+?[0-9() -]+$/.test(phone.value.trim()) || digits < 7 || digits > 15) {
    event.preventDefault();
    phone.setCustomValidity("請輸入 7 至 15 位數字，可含空格、括號或連字號。");
    phone.reportValidity();
  }
});
limits();
document.querySelector(".notice[role=alert]")?.focus();
window.addEventListener("pageshow", event => {
  if (event.persisted) updateRooms();
});
