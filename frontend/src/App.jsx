import React from 'react'
import { Activity, Bell, BrainCircuit, ChartNoAxesCombined, FileBarChart, LayoutDashboard, Map, Radio, Plane } from 'lucide-react'
import { NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import Overview from './pages/Overview'
import { FlightDetail, Flights } from './pages/Flights'
import Analytics from './pages/Analytics'
import FlightMap from './pages/FlightMap'
import Prediction from './pages/Prediction'
import Alerts from './pages/Alerts'
import Reports from './pages/Reports'
import { useRequest } from './hooks/useRequest'

const items = [
  ['/', 'Overview', LayoutDashboard, Overview, 'Flight operations and environmental monitoring'],
  ['/flights', 'Flight Management', Plane, Flights, 'Import and review independent telemetry missions'],
  ['/analytics', 'Environmental Analytics', ChartNoAxesCombined, Analytics, 'Explore sensor measurements across flights'],
  ['/map', 'GPS & Pollution Map', Map, FlightMap, 'Inspect flight tracks and locations with elevated readings'],
  ['/predictions', 'AI Prediction Studio', BrainCircuit, Prediction, 'Train, compare, and run direct forecasts'],
  ['/alerts', 'Alerts & Monitoring', Bell, Alerts, 'Review threshold crossings and adjust demonstration limits'],
  ['/reports', 'Reports', FileBarChart, Reports, 'Export telemetry, environmental findings, and model performance'],
]

export default function App() {
  const location = useLocation()
  const route = items.find(([path]) => path === location.pathname) || items[1]
  const backend = useRequest('/analytics/sensors')
  return <div className="shell">
    <aside className="sidebar">
      <NavLink className="brand" to="/"><span className="brand-icon"><Activity size={25} /></span>
        <span><strong>AeroSense AI</strong><small>ENVIRONMENTAL INTELLIGENCE</small></span></NavLink>
      <nav aria-label="Primary navigation">{items.map(([path, label, Icon]) =>
        <NavLink key={path} to={path} end={path === '/'}><Icon size={18} />{label}</NavLink>)}</nav>
      <div className="side-note"><Radio size={17} /><div><strong>Simulation workspace</strong><small>Seeded data is synthetic</small></div></div>
    </aside>
    <div className="workspace">
      <header className="top"><span>Environmental monitoring</span><span className="connection">
        <i className={backend.data ? 'connected' : ''}/>{backend.data ? 'API connected' : backend.error ? 'API unavailable' : 'Connecting'}
      </span></header>
      <main>
        <div className="page-heading"><h1>{location.pathname === '/' ? 'Mission overview' : route[1]}</h1><p>{route[4]}</p></div>
        <Routes>{items.map(([path, , , Page]) => <Route key={path} path={path} element={<Page />} />)}
          <Route path="/flights/:id" element={<FlightDetail />} /><Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  </div>
}
