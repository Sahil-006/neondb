"use client";
import { useEffect, useState } from "react";
import { api } from "../api";

const REFRESH_MS = 4000;
const PAGE_SIZE = 5;

export default function Dashboard() {
  const [providers, setProviders] = useState([]);
  const [search, setSearch] = useState("");
  const [serviceId, setServiceId] = useState("");
  const [tick, setTick] = useState(0);
  const [error, setError] = useState("");

  // Polling: each tick reloads the totals and every provider's leads.
  useEffect(() => {
    let last = null;
    const timer = setInterval(async () => {
      if (document.hidden) return; // no requests from a background tab
      try {
        const { stamp } = await api("/api/providers/stamp");
        if (last !== stamp) setTick((t) => t + 1);
        last = stamp;
        setError("");
      } catch (e) {
        setError(e.message);
      }
    }, REFRESH_MS);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    api("/api/providers")
      .then((data) => { setProviders(data); setError(""); })
      .catch((e) => setError(e.message));
  }, [tick]);

  return (
    <>
      <h1>Provider dashboard</h1>
      <div className="row">
        <input placeholder="Search leads" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
          <option value="">All services</option>
          <option value="1">Service 1</option>
          <option value="2">Service 2</option>
          <option value="3">Service 3</option>
        </select>
      </div>
      {error && <p className="error">{error}</p>}
      {!providers.length && !error && <p>Loading...</p>}
      <div className="grid">
        {providers.map((p) => (
          <ProviderCard key={`${p.id}|${search}|${serviceId}`} provider={p}
            search={search} serviceId={serviceId} tick={tick} />
        ))}
      </div>
    </>
  );
}

function ProviderCard({ provider, search, serviceId, tick }) {
  const [page, setPage] = useState(1);
  const [leads, setLeads] = useState({ total: 0, items: [] });

  useEffect(() => {
    let stale = false;
    const params = new URLSearchParams({ page, page_size: PAGE_SIZE, search });
    if (serviceId) params.set("service_id", serviceId);
    api(`/api/providers/${provider.id}/leads?${params}`)
      .then((data) => { if (!stale) setLeads(data); })
      .catch(() => {}); // the next tick tries again
    return () => { stale = true; };
  }, [provider.id, page, search, serviceId, tick]);

  const pages = Math.max(1, Math.ceil(leads.total / PAGE_SIZE));

  return (
    <section className="card">
      <h2>{provider.name}{!provider.is_active && " (inactive)"}</h2>
      <div className="row">
        {provider.services.map((s) => <span className="tag" key={s}>{s}</span>)}
      </div>
      <progress max={provider.monthly_quota}
        value={provider.monthly_quota - provider.remaining_quota} />
      <p>
        Quota: {provider.monthly_quota} · Remaining: <b>{provider.remaining_quota}</b> · Total
        received: <b>{provider.total_leads}</b>
      </p>
      {leads.items.map((lead) => (
        <div className="lead" key={lead.id}>
          <b>{lead.name}</b> · {lead.mobile} · {lead.city}<br />
          {lead.service}: {lead.description}<br />
          <small>{new Date(lead.received_at).toLocaleString()}</small>
        </div>
      ))}
      {!leads.items.length && <p>No leads to show.</p>}
      <div className="row">
        <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page} of {pages}</span>
        <button disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
      </div>
    </section>
  );
}
