export async function api(path, { body, adminKey, method } = {}) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  if (adminKey) headers["x-admin-key"] = adminKey;

  const res = await fetch(path, {
    method: method || (body ? "POST" : "GET"),
    headers,
    body: body ? JSON.stringify(body) : undefined,
    cache: "no-store",
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    const message = Array.isArray(detail) ? detail.map((d) => d.msg).join(", ") : detail;
    throw new Error(message || `Request failed (${res.status})`);
  }
  return data;
}
