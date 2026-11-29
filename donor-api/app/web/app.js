"use strict";

const byId = (id) => document.getElementById(id);
const form = byId("predict-form");
const submit = form.querySelector("[type=submit]");
const features = [
  { key: "recency", label: "С последней донации", unit: "мес.", min: 0, max: 74, median: 7 },
  { key: "frequency", label: "Всего донаций", unit: "раз", min: 1, max: 50, median: 4 },
  { key: "history", label: "С первой донации", unit: "мес.", min: 2, max: 98, median: 28 },
];
const examples = [[2, 50, 98], [11, 3, 23], [18, 4, 12]];
const exampleButtons = [...document.querySelectorAll("[data-example]")];
const labels = ["Не сдавал кровь", "Сдал кровь"];
const percent = new Intl.NumberFormat("ru-RU", { style: "percent", maximumFractionDigits: 1 });
const dateTime = new Intl.DateTimeFormat("ru-RU", { dateStyle: "short", timeStyle: "short" });
let currentPrediction = null;

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

async function api(path, options) {
  let response;
  try {
    response = await fetch(path, { cache: "no-store", ...options });
  } catch {
    throw new Error("Нет связи с сервером. Проверьте, что FastAPI запущен.");
  }
  const data = response.headers.get("content-type")?.includes("application/json")
    ? await response.json()
    : null;
  if (!response.ok) {
    const message = typeof data?.detail === "string" ? data.detail : "Сервер не смог выполнить запрос.";
    throw Object.assign(new Error(message), { status: response.status, detail: data?.detail });
  }
  return data;
}

function fieldError(key, message) {
  const field = byId(key);
  const feedback = byId(key + "-error");
  field.setAttribute("aria-invalid", String(Boolean(message)));
  feedback.textContent = message;
  feedback.hidden = !message;
}

function showAlert(id, message) {
  const alert = byId(id);
  alert.textContent = message;
  alert.hidden = !message;
}

function clearFormErrors() {
  features.forEach(({ key }) => fieldError(key, ""));
  showAlert("form-error", "");
}

function selectExample(selected) {
  exampleButtons.forEach((button, index) => {
    button.setAttribute("aria-pressed", String(selected === index));
  });
}

function setFormValues(values) {
  features.forEach(({ key }, index) => { byId(key).value = values[index]; });
}

function clearResult() {
  currentPrediction = null;
  byId("prediction").hidden = true;
  byId("empty").hidden = false;
}

function requestProfile() {
  const profile = {};
  for (const { key } of features) {
    const raw = byId(key).value.trim();
    if (raw === "") continue;
    const number = Number(raw);
    profile[key] = /^-?\d+$/.test(raw) && Number.isSafeInteger(number) ? number : raw;
  }
  return profile;
}

function showRequestError(error) {
  if (error.status !== 422 || !Array.isArray(error.detail)) {
    showAlert("form-error", error.message);
    return;
  }
  let firstField;
  for (const issue of error.detail) {
    const feature = features.find(({ key }) => key === issue.loc?.[1]);
    if (!feature && issue.type === "value_error") {
      fieldError("history", "С первой донации должно пройти не меньше месяцев, чем с последней.");
      firstField ??= "history";
    }
    if (!feature) continue;
    const { key, min, max } = feature;
    const messages = {
      missing: "Заполните поле.",
      int_type: "Введите целое число.",
      greater_than_equal: `Допустимый диапазон — от ${min} до ${max}.`,
      less_than_equal: `Допустимый диапазон — от ${min} до ${max}.`,
    };
    fieldError(key, messages[issue.type] || "Проверьте значение поля.");
    firstField ??= key;
  }
  showAlert("form-error", "API вернул 422. Проверьте введённые данные.");
  return firstField;
}

function renderProfile(profile) {
  const rows = features.map(({ key, label, unit, min, max, median }) => {
    const value = profile[key];
    const position = (number) => ((number - min) / (max - min)) * 100 + "%";
    const scale = element("div", "", "scale");
    scale.setAttribute("aria-hidden", "true");
    scale.title = `Диапазон ${min}–${max}. Медиана ${median}`;
    const reference = element("span", "", "median");
    const marker = element("span", "", "user-value");
    reference.style.left = position(median);
    marker.style.left = position(value);
    scale.append(reference, marker);
    const row = element("div", "", "profile-row");
    row.setAttribute("role", "img");
    row.setAttribute("aria-label", `${label} ${value} ${unit}, медиана ${median}`);
    row.append(
      element("span", label, "profile-name"),
      scale,
      element("span", `${value} ${unit}`, "profile-value")
    );
    return row;
  });
  byId("profile").replaceChildren(...rows);
}

function renderPrediction(record, action) {
  const { id, profile, probability, predicted_class } = record;
  currentPrediction = id;
  byId("predicted").textContent = labels[predicted_class];
  byId("score").textContent = percent.format(predicted_class === 1 ? probability : 1 - probability);
  byId("yes-label").textContent = percent.format(probability);
  byId("no-label").textContent = percent.format(1 - probability);
  byId("yes-bar").style.width = probability * 100 + "%";
  byId("no-bar").style.width = (1 - probability) * 100 + "%";
  byId("record-meta").textContent = `Прогноз № ${id} · ${action}`;
  byId("record-json").href = `/predictions/${id}`;
  renderProfile(profile);
  byId("prediction").hidden = false;
  byId("empty").hidden = true;
}

function renderHistory(records) {
  const rows = records.map(({ id, profile, probability, created_at }) => {
    const row = document.createElement("tr");
    for (const text of [String(id), features.map(({ key }) => profile[key]).join(" / "),
      percent.format(probability), dateTime.format(new Date(created_at))]) {
      row.append(element("td", text));
    }
    const actions = element("td", "", "row-actions");
    for (const [action, label] of [["open", "Открыть"], ["delete", "Удалить"]]) {
      const button = element("button", label, action === "delete" ? "btn delete" : "btn");
      button.type = "button";
      button.dataset.action = action;
      button.dataset.id = id;
      button.setAttribute("aria-label", `${label} прогноз № ${id}`);
      actions.append(button);
    }
    row.append(actions);
    return row;
  });
  byId("saved-rows").replaceChildren(...rows);
  byId("history-table").hidden = rows.length === 0;
}

async function loadHistory(message) {
  showAlert("history-error-message", "");
  try {
    const records = await api("/predictions?limit=20");
    renderHistory(records);
    byId("history-status").textContent = message ||
      (records.length ? "" : "Сохранённых прогнозов пока нет.");
  } catch (error) {
    byId("history-status").textContent = "";
    showAlert("history-error-message", error.message);
  }
}

function setBusy(busy) {
  const actions = document.querySelectorAll(".controls button, .submit, #refresh-history, #saved-rows button");
  actions.forEach((button) => { button.disabled = busy; });
  features.forEach(({ key }) => { byId(key).readOnly = busy; });
}

exampleButtons.forEach((button, index) => {
  button.addEventListener("click", () => {
    setFormValues(examples[index]);
    selectExample(index);
    clearFormErrors();
    clearResult();
  });
});

form.addEventListener("input", () => {
  selectExample(null);
  clearFormErrors();
  clearResult();
});

byId("reset").addEventListener("click", () => {
  form.reset();
  selectExample(null);
  clearFormErrors();
  clearResult();
  byId(features[0].key).focus();
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  clearFormErrors();
  clearResult();
  setBusy(true);
  submit.textContent = "Рассчитываем…";
  let focusTarget;
  try {
    const record = await api("/predictions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestProfile()),
    });
    renderPrediction(record, "сохранён · HTTP 201");
    await loadHistory();
  } catch (error) {
    focusTarget = showRequestError(error);
  } finally {
    setBusy(false);
    submit.textContent = "Рассчитать прогноз";
    if (focusTarget) byId(focusTarget).focus();
  }
});

byId("refresh-history").addEventListener("click", async () => {
  setBusy(true);
  await loadHistory("Журнал обновлён.");
  setBusy(false);
  byId("refresh-history").focus();
});

byId("saved-rows").addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  const { id, action } = button.dataset;
  if (action === "delete" && !window.confirm(`Удалить прогноз № ${id}?`)) return;

  setBusy(true);
  showAlert("history-error-message", "");
  let focusTarget = byId("refresh-history");
  try {
    if (action === "open") {
      const record = await api(`/predictions/${id}`);
      setFormValues(features.map(({ key }) => record.profile[key]));
      selectExample(null);
      clearFormErrors();
      renderPrediction(record, "загружен из журнала · HTTP 200");
      focusTarget = byId("result-title");
    } else {
      await api(`/predictions/${id}`, { method: "DELETE" });
      if (String(currentPrediction) === id) clearResult();
      await loadHistory(`Прогноз № ${id} удалён · HTTP 204.`);
    }
  } catch (error) {
    if (error.status === 404) await loadHistory();
    showAlert("history-error-message", error.message);
  } finally {
    setBusy(false);
    focusTarget.focus();
  }
});

byId("about-link").addEventListener("click", () => { byId("about").open = true; });
setBusy(true);
loadHistory().finally(() => setBusy(false));
