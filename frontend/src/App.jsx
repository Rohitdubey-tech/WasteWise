import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Loading } from "./components/States";
import { homeFor, useAuth } from "./hooks/useAuth";
import MainLayout from "./layouts/MainLayout";
import Login from "./pages/Login";

// Each page is its own chunk, loaded when first opened.
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Bins = lazy(() => import("./pages/Bins"));
const Forecasts = lazy(() => import("./pages/Forecasts"));
const RoutePlanner = lazy(() => import("./pages/RoutePlanner"));
const Analytics = lazy(() => import("./pages/Analytics"));
const ModelInsights = lazy(() => import("./pages/ModelInsights"));
const Driver = lazy(() => import("./pages/Driver"));
const Users = lazy(() => import("./pages/Users"));
const NotFound = lazy(() => import("./pages/NotFound"));

const STAFF = ["admin", "planner"];

function Guard({ roles, children }) {
  const { user, ready } = useAuth();
  const location = useLocation();
  if (!ready) return <Loading label="Signing in…" height={300} />;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user)} replace />;
  return children;
}

const page = (el, roles) => (
  <Guard roles={roles}>
    <Suspense fallback={<Loading height={300} />}>{el}</Suspense>
  </Guard>
);

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Login />} />
        <Route
          element={
            <Guard>
              <MainLayout />
            </Guard>
          }
        >
          <Route index element={page(<Dashboard />, STAFF)} />
          <Route path="bins" element={page(<Bins />)} />
          <Route path="forecasts" element={page(<Forecasts />, STAFF)} />
          <Route path="routes" element={page(<RoutePlanner />, STAFF)} />
          <Route path="driver" element={page(<Driver />)} />
          <Route path="analytics" element={page(<Analytics />, STAFF)} />
          <Route path="model" element={page(<ModelInsights />, STAFF)} />
          <Route path="users" element={page(<Users />, ["admin"])} />
          <Route path="*" element={page(<NotFound />)} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
