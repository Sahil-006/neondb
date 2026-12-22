"use client";
import { useState } from "react";
import { api } from "../api";

const EMPTY = { name: "", mobile: "", city: "", service_id: "1", description: "" };

export default function RequestService() {
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      await api("/api/leads", { body: { ...form, service_id: Number(form.service_id) } });
      setForm(EMPTY);
      setMessage({ text: "Thank you, your enquiry has been received." });
    } catch (error) {
      setMessage({ text: error.message, isError: true });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Request a service</h1>
      <p>Tell us what you need and we will connect you with providers.</p>
      <form className="form card" onSubmit={submit}>
        <label>Your name<input required placeholder="Your name" value={form.name} onChange={set("name")} /></label>
        <label>Mobile number<input required type="tel" placeholder="Mobile number" value={form.mobile} onChange={set("mobile")} /></label>
        <label>City<input required placeholder="City" value={form.city} onChange={set("city")} /></label>
        <select value={form.service_id} onChange={set("service_id")}>
          <option value="1">Service 1</option>
          <option value="2">Service 2</option>
          <option value="3">Service 3</option>
        </select>
        <textarea required rows={4} maxLength={1000} placeholder="Describe your requirement"
          value={form.description} onChange={set("description")} />
        <button disabled={busy}>{busy ? "Submitting..." : "Submit"}</button>
      </form>
      {message && <p className={message.isError ? "error" : ""}>{message.text}</p>}
    </>
  );
}
