import { Link, Route, Routes } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import Stats from "./pages/Stats";
import Sleep from "./pages/Sleep";
import SyncStatus from "./components/SyncStatus";

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <nav className="nav">
          <Link to="/">Дашборд</Link>
          <Link to="/stats">Активность</Link>
          <Link to="/sleep">Сон</Link>
        </nav>
        <SyncStatus />
      </header>
      <main className="content">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/stats" element={<Stats />} />
          <Route path="/sleep" element={<Sleep />} />
        </Routes>
      </main>
    </div>
  );
}
