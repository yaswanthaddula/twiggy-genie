const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

const TOKEN_STORAGE_KEY = "twiggy_genie_token";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  }
}

export function clearStoredToken() {
  localStorage.removeItem(TOKEN_STORAGE_KEY);
}

function extractErrorMessage(data, fallback) {
  if (!data) return fallback;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail) && data.detail.length > 0) {
    const first = data.detail[0];
    return first?.msg || fallback;
  }
  return fallback;
}

async function apiRequest(path, { method = "GET", body, token } = {}) {
  const headers = {
    Accept: "application/json",
  };

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const message = extractErrorMessage(
      data,
      `Request failed with status ${response.status}`
    );
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

function buildQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      qs.set(key, String(value));
    }
  });
  const str = qs.toString();
  return str ? `?${str}` : "";
}

export async function checkBackendHealth() {
  try {
    const data = await apiRequest("/health");
    return { ok: true, data };
  } catch (err) {
    return {
      ok: false,
      error: err?.message || "Unable to reach backend",
    };
  }
}

export function registerUser(payload) {
  return apiRequest("/api/auth/register", {
    method: "POST",
    body: payload,
  });
}

export function verifyEmail(payload) {
  return apiRequest("/api/auth/verify-email", {
    method: "POST",
    body: payload,
  });
}

export function resendVerification(payload) {
  return apiRequest("/api/auth/resend-verification", {
    method: "POST",
    body: payload,
  });
}

export function forgotPassword(payload) {
  return apiRequest("/api/auth/forgot-password", {
    method: "POST",
    body: payload,
  });
}

export function verifyResetOtp(payload) {
  return apiRequest("/api/auth/verify-reset-otp", {
    method: "POST",
    body: payload,
  });
}

export function resetPassword(payload) {
  return apiRequest("/api/auth/reset-password", {
    method: "POST",
    body: payload,
  });
}

export function loginUser(payload) {
  return apiRequest("/api/auth/login", {
    method: "POST",
    body: payload,
  });
}

export function fetchCurrentUser(token) {
  return apiRequest("/api/auth/me", {
    method: "GET",
    token,
  });
}

export function updateUserProfile(payload, token) {
  return apiRequest("/api/auth/profile", {
    method: "PUT",
    body: payload,
    token,
  });
}

// Restaurants & Menu
export function fetchRestaurants(params = {}) {
  return apiRequest(`/api/restaurants${buildQuery(params)}`);
}

export function fetchRestaurantMenu(restaurantId, params = {}) {
  return apiRequest(
    `/api/restaurants/${encodeURIComponent(restaurantId)}/menu${buildQuery(params)}`
  );
}

// Cart
export function fetchCart(token) {
  return apiRequest("/api/cart", { method: "GET", token });
}

export function addCartItem(dishId, quantity, token) {
  return apiRequest("/api/cart/items", {
    method: "POST",
    body: { dish_id: dishId, quantity },
    token,
  });
}

export function updateCartItem(itemId, quantity, token) {
  return apiRequest(`/api/cart/items/${itemId}`, {
    method: "PUT",
    body: { quantity },
    token,
  });
}

export function removeCartItem(itemId, token) {
  return apiRequest(`/api/cart/items/${itemId}`, {
    method: "DELETE",
    token,
  });
}

export function clearCart(token) {
  return apiRequest("/api/cart", {
    method: "DELETE",
    token,
  });
}

// Orders
export function placeOrder(payload, token) {
  return apiRequest("/api/orders", {
    method: "POST",
    body: payload || {},
    token,
  });
}

export function fetchOrders(token) {
  return apiRequest("/api/orders", {
    method: "GET",
    token,
  });
}

export function cancelOrder(orderId, token) {
  return apiRequest(`/api/orders/${orderId}/cancel`, {
    method: "POST",
    token,
  });
}

export function advanceOrder(orderId, token) {
  return apiRequest(`/api/orders/${orderId}/advance`, {
    method: "POST",
    token,
  });
}

// Genie AI Agent (SSE)
export function fetchAgentSessions(token) {
  return apiRequest("/api/agent/sessions", {
    method: "GET",
    token,
  });
}

export async function streamGenieChat({
  message,
  sessionId,
  token,
  signal,
  onEvent,
}) {
  const response = await fetch(`${API_BASE_URL}/api/agent/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      message,
      session_id: sessionId || null,
    }),
    signal,
  });

  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(
      extractErrorMessage(data, `Agent request failed (${response.status})`)
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const frames = buffer.split("\n\n");
    buffer = frames.pop() || "";

    for (const frame of frames) {
      if (!frame.trim()) continue;
      let eventName = "message";
      const dataLines = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event:")) {
          eventName = line.slice(6).trim();
        } else if (line.startsWith("data:")) {
          dataLines.push(line.slice(5).trim());
        }
      }
      if (dataLines.length > 0) {
        const rawData = dataLines.join("\n");
        try {
          onEvent?.(eventName, JSON.parse(rawData));
        } catch {
          onEvent?.(eventName, { raw: rawData });
        }
      }
    }
  }
}

export { API_BASE_URL };
