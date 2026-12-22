"use client";
import { useState } from "react";
import { api } from "../api";

function summarize(data) {
  if (Array.isArray(data)) return data.map((p) => `${p.name}: ${p.remaining} remaining`);
  if (data.pending_allocations)
    return [`Pending leads: ${data.pending_allocations.length}`,
      `Unsent notifications: ${data.unsent_notifications.length}`];
  if (data.result) {
    const r = data.result;
    return r.first_call
      ? [`First call: ${r.first_call.result}`, `Second call: ${r.second_call.result}`]
      : [`Payment ${data.payment_id}: ${r.result}`];
  }
  return Object.entries(data)
    .filter(([, value]) => typeof value !== "object")
    .map(([key, value]) => `${key.replaceAll("_", " ")}: ${value}`);
}

export default function TestTools() {
  const [adminKey, setAdminKey] = useState("");
  const [providerId, setProviderId] = useState("1");
  const [serviceId, setServiceId] = useState("");
  const [fail, setFail] = useState(false);
  const [busy, setBusy] = useState(false);
  const [output, setOutput] = useState({ title: "Results appear here." });

  async function run(label, action) {
    setBusy(true);
    setOutput({ title: `${label}: running...` });
    try {
      const data = await action();
      setOutput({ title: label, data });
    } catch (error) {
      setOutput({ title: label, error: error.message });
    } finally {
      setBusy(false);
    }
  }

  const generate = (count) => run(`Generate ${count}`, () =>
    api("/api/test/generate-leads", {
      adminKey,
      body: { count, service_id: serviceId ? Number(serviceId) : null, fail_notifications: fail },
    }));

  // Every payment test starts from a fresh pending payment.
  const payment = (scenario) => run(`Payment: ${scenario}`, async () => {
    const { payment_id } = await api("/api/subscribe", { body: { provider_id: Number(providerId) } });
    const result = await api("/api/test/simulate-payment", { adminKey, body: { payment_id, scenario } });
    return { payment_id, result };
  });

  const post = (label, path) => run(label, () => api(path, { adminKey, method: "POST" }));
  const off = busy || !adminKey;

  return (
    <>
      <h1>Test tools</h1>
      <input type="password" placeholder="Admin key" value={adminKey}
        onChange={(e) => setAdminKey(e.target.value)} />

      <h3>Leads</h3>
      <div className="row">
        <select value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
          <option value="">Mixed services</option>
          <option value="1">Service 1</option>
          <option value="2">Service 2</option>
          <option value="3">Service 3</option>
        </select>
        <label><input type="checkbox" checked={fail} onChange={(e) => setFail(e.target.checked)} /> Fail emails</label>
        {[1, 10, 20].map((n) => (
          <button key={n} disabled={off} onClick={() => generate(n)}>Generate {n}</button>
        ))}
      </div>

      <h3>Payments</h3>
      <div className="row">
        <select value={providerId} onChange={(e) => setProviderId(e.target.value)}>
          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>Provider {n}</option>)}
        </select>
        <button disabled={off} onClick={() => payment("success")}>Successful</button>
        <button disabled={off} onClick={() => payment("failed")}>Failed</button>
        <button disabled={off} onClick={() => payment("duplicate")}>Duplicate webhook</button>
        <button disabled={off} onClick={() => payment("invalid_signature")}>Invalid signature</button>
      </div>

      <h3>Status and retry</h3>
      <div className="row">
        <button disabled={busy} onClick={() => run("Provider quotas", async () =>
          (await api("/api/providers")).map((p) => ({ name: p.name, remaining: p.remaining_quota })))}>
          View quotas
        </button>
        <button disabled={off} onClick={() => run("Pending", () => api("/api/test/pending", { adminKey }))}>View pending</button>
        <button disabled={off} onClick={() => post("Retry allocations", "/api/test/retry-allocations")}>Retry allocations</button>
        <button disabled={off} onClick={() => post("Retry notifications", "/api/test/retry-notifications")}>Retry notifications</button>
      </div>

      <section className="card">
        <h3>{output.title}</h3>
        {output.error && <p className="error">{output.error}</p>}
        {output.data && (
          <>
            {summarize(output.data).map((line) => <p key={line}>{line}</p>)}
            <details>
              <summary>Full response</summary>
              <pre>{JSON.stringify(output.data, null, 2)}</pre>
            </details>
          </>
        )}
      </section>
    </>
  );
}
