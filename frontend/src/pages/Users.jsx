import { useState } from "react";
import { Check, UserMinus, X } from "lucide-react";
import Card from "../components/Card";
import PageHeader from "../components/PageHeader";
import { Async } from "../components/States";
import { useAuth } from "../hooks/useAuth";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const EMPTY = { name: "", email: "", role: "driver", truck_id: 1, password: "" };

function PendingRow({ u, onDone, onError }) {
  const [role, setRole] = useState(u.role);
  const [truck, setTruck] = useState(1);
  const [busy, setBusy] = useState(false);
  const approve = async () => {
    setBusy(true);
    try {
      await api.approveUser(u.id, { role, truck_id: role === "driver" ? truck : null });
      onDone(`${u.name} can now sign in as ${role}.`);
    } catch (e) {
      onError(e.message);
      setBusy(false);
    }
  };
  const reject = async () => {
    if (!window.confirm(`Reject the request from ${u.name}?`)) return;
    setBusy(true);
    try {
      await api.removeUser(u.id);
      onDone(`Request from ${u.name} rejected.`);
    } catch (e) {
      onError(e.message);
      setBusy(false);
    }
  };
  return (
    <tr>
      <td className="strong">{u.name}</td>
      <td>{u.email}</td>
      <td className="muted small">{u.created_at ? new Date(u.created_at).toLocaleString() : "—"}</td>
      <td>
        <select className="input small" value={role} onChange={(e) => setRole(e.target.value)} aria-label={`Role for ${u.name}`}>
          <option value="driver">Driver</option>
          <option value="planner">Planner</option>
          <option value="admin">Admin</option>
        </select>
      </td>
      <td>
        <select className="input small" value={truck} disabled={role !== "driver"} onChange={(e) => setTruck(Number(e.target.value))} aria-label={`Truck for ${u.name}`}>
          {[1, 2, 3, 4, 5, 6].map((n) => (
            <option key={n} value={n}>
              Truck {n}
            </option>
          ))}
        </select>
      </td>
      <td className="num">
        <div className="badge-row" style={{ justifyContent: "flex-end" }}>
          <button className="btn small" onClick={approve} disabled={busy}>
            <Check size={13} aria-hidden /> Approve
          </button>
          <button className="btn btn-ghost small" onClick={reject} disabled={busy}>
            <X size={13} aria-hidden /> Reject
          </button>
        </div>
      </td>
    </tr>
  );
}

export default function Users() {
  const { user: me } = useAuth();
  const users = useApi(() => api.users(), []);
  const [form, setForm] = useState(EMPTY);
  const [msg, setMsg] = useState(null);
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: k === "truck_id" ? Number(e.target.value) : e.target.value }));

  const create = async (e) => {
    e.preventDefault();
    setMsg(null);
    try {
      const u = await api.createUser({ ...form, truck_id: form.role === "driver" ? form.truck_id : null });
      setMsg({ ok: true, text: `Added ${u.name}.` });
      setForm(EMPTY);
      users.reload();
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    }
  };

  const remove = async (u) => {
    if (!window.confirm(`Remove ${u.name}? They will no longer be able to sign in.`)) return;
    try {
      await api.removeUser(u.id);
      users.reload();
    } catch (err) {
      setMsg({ ok: false, text: err.message });
    }
  };

  return (
    <div className="page">
      <PageHeader description="Who can sign in, and what they can do. Admins manage users and retraining; planners see forecasts, analytics and routes; drivers see their own route and record pickups." />
      <Async result={users} height={0}>
        {(rows) => {
          const pending = rows.filter((u) => u.status === "pending");
          if (!pending.length) return null;
          return (
            <Card title={`Waiting for approval (${pending.length})`} subtitle="People who registered from the sign-in page. Choose their access, then approve." bodyClass="flush">
              <table className="table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Requested</th>
                    <th>Role</th>
                    <th>Truck</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {pending.map((u) => (
                    <PendingRow
                      key={u.id}
                      u={u}
                      onDone={(text) => {
                        setMsg({ ok: true, text });
                        users.reload();
                      }}
                      onError={(text) => setMsg({ ok: false, text })}
                    />
                  ))}
                </tbody>
              </table>
            </Card>
          );
        }}
      </Async>
      <Card title="Add a user">
        <form className="users-form" onSubmit={create}>
          <label>
            Name
            <input className="input" value={form.name} onChange={set("name")} required />
          </label>
          <label>
            Email
            <input className="input" type="email" value={form.email} onChange={set("email")} required />
          </label>
          <label>
            Role
            <select className="input" value={form.role} onChange={set("role")}>
              <option value="driver">Driver</option>
              <option value="planner">Planner</option>
              <option value="admin">Admin</option>
            </select>
          </label>
          <label>
            Truck
            <select className="input" value={form.truck_id} onChange={set("truck_id")} disabled={form.role !== "driver"}>
              {[1, 2, 3, 4, 5, 6].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <label>
            Temporary password
            <input className="input" type="password" minLength={8} value={form.password} onChange={set("password")} required autoComplete="new-password" />
          </label>
          <button className="btn">Add user</button>
        </form>
        {msg && <div className={`banner ${msg.ok ? "history" : "error"} mt`}>{msg.text}</div>}
      </Card>
      <Card title="Users" bodyClass="flush">
        <Async result={users} height={200}>
          {(all) => {
            const rows = all.filter((u) => u.status !== "pending");
            return (
            <table className="table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email</th>
                  <th>Role</th>
                  <th>Truck</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.map((u) => (
                  <tr key={u.id}>
                    <td className="strong">{u.name}</td>
                    <td>{u.email}</td>
                    <td>
                      <span className="role-tag">{u.role}</span>
                    </td>
                    <td>{u.truck_id ?? "—"}</td>
                    <td className="num">
                      {u.id !== me.id && (
                        <button className="btn btn-ghost small" onClick={() => remove(u)}>
                          <UserMinus size={13} aria-hidden /> Remove
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            );
          }}
        </Async>
      </Card>
    </div>
  );
}
