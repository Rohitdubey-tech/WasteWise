import { useState } from "react";
import { UserMinus } from "lucide-react";
import Card from "../components/Card";
import PageHeader from "../components/PageHeader";
import { Async } from "../components/States";
import { useAuth } from "../hooks/useAuth";
import { useApi } from "../hooks/useApi";
import { api } from "../services/api";

const EMPTY = { name: "", email: "", role: "driver", truck_id: 1, password: "" };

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
          {(rows) => (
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
          )}
        </Async>
      </Card>
    </div>
  );
}
