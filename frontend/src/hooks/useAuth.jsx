import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, auth } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!auth.token()) {
      setReady(true);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => auth.set(null))
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    const onLogout = () => setUser(null);
    window.addEventListener("wastewise:logout", onLogout);
    return () => window.removeEventListener("wastewise:logout", onLogout);
  }, []);

  const login = useCallback(async (email, password) => {
    const res = await api.login(email, password);
    auth.set(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  // Adopt a session returned by registration or demo sign-in.
  const adopt = useCallback((res) => {
    auth.set(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const logout = useCallback(() => {
    auth.set(null);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, ready, login, adopt, logout, isStaff: user && user.role !== "driver" }),
    [user, ready, login, adopt, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}

export function homeFor(user) {
  return user?.role === "driver" ? "/driver" : "/";
}
