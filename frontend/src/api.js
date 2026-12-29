const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  const text = await res.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = { detail: text };
  }
  if (!res.ok) {
    const message =
      (data && (data.detail || data.message)) ||
      `Request failed with status ${res.status}`;
    throw new Error(typeof message === "string" ? message : JSON.stringify(message));
  }
  return data;
}

export const api = {
  health: () => request("/health"),
  palettes: () => request("/palettes"),
  importMyntraCsv: (stylesFile, imagesFile = null) => {
    const form = new FormData();
    form.append("styles_csv", stylesFile);
    if (imagesFile) form.append("images_csv", imagesFile);
    return request("/catalog/import-myntra-csv", { method: "POST", body: form });
  },
  catalog: () => request("/catalog"),
  weather: (city) => request(`/weather?city=${encodeURIComponent(city)}`),
  consent: (payload) =>
    request("/consent", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  getMe: (userId) => request(`/me/${userId}`),
  updatePreferences: (userId, payload) =>
    request(`/me/${userId}/preferences`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  analyzeSkin: (userId, file) => {
    const form = new FormData();
    form.append("image", file);
    const qs = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
    return request(`/analyze-skin${qs}`, {
      method: "POST",
      body: form,
    });
  },
  bodyType: (userId, measurements) => {
    const qs = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
    return request(`/body-type${qs}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(measurements),
    });
  },
  recommendations: (payload) =>
    request("/recommendations", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  feedback: (payload) =>
    request("/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  tryOn: (garmentId, userId, options = {}) =>
    request("/tryon", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        garment_id: garmentId,
        user_id: userId || null,
        person_image_base64: options.personImageBase64 || null,
        angles: options.angles || 8,
      }),
    }),
  deleteMe: (userId) =>
    request(`/me/${userId}`, {
      method: "DELETE",
    }),
};
