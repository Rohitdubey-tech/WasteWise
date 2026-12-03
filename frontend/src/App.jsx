import { BrowserRouter, Route, Routes } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import Analytics from "./pages/Analytics";
import Bins from "./pages/Bins";
import Dashboard from "./pages/Dashboard";
import Forecasts from "./pages/Forecasts";
import ModelInsights from "./pages/ModelInsights";
import NotFound from "./pages/NotFound";
import RoutePlanner from "./pages/RoutePlanner";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>
          <Route index element={<Dashboard />} />
          <Route path="bins" element={<Bins />} />
          <Route path="forecasts" element={<Forecasts />} />
          <Route path="routes" element={<RoutePlanner />} />
          <Route path="analytics" element={<Analytics />} />
          <Route path="model" element={<ModelInsights />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
