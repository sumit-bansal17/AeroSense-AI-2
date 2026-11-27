import React from 'react'
import { Activity, Bell, BrainCircuit, Droplets, MapPin, Plane, Route, Thermometer, Wind } from 'lucide-react'
import { Link } from 'react-router-dom'
import { MissionTable, Panel, State, Trend } from '../components/Shared'
import { useRequest } from '../hooks/useRequest'
import { number, sensors } from '../services/api'

export default function Overview() {
  const result = useRequest('/analytics/summary')
  return <State result={result}>{s => <>
    <div className="stats">
      {[
        ['Drone flights', s.flights, '', Plane], ['Sensor readings', s.readings, '', Activity],
        ['Distance covered', s.distance_km, 'km', Route], ['Avg. temperature', s.averages.temperature, '°C', Thermometer],
        ['Avg. humidity', s.averages.humidity, '%', Droplets], ['Avg. air quality', s.averages.iaq, 'IAQ', Wind],
        ['Alert records', s.alerts, '', Bell], ['Critical locations', s.hotspots, '', MapPin],
        ['Trained configurations', s.models, '', BrainCircuit],
      ].map(([label,value,unit,Icon]) => <div className="metric" key={label}>
        <Icon size={17}/><span>{label}</span><strong>{number(value)} <small>{unit}</small></strong>
      </div>)}
    </div>
    <div className="overview-grid">
      <Panel title="Environmental trends" description="Daily averages · latest 30 observed dates">
        <Trend data={s.trend} xKey="day" xFormat={v => String(v).slice(5)} lines={[
          ['humidity', 'Humidity (%)'], ['temperature', 'Temperature (°C)'], ['iaq', 'Simulated IAQ'],
        ]} />
      </Panel>
      <Panel title="Gas sensor responses" description="Mean unitless scores across all valid readings">
        <div className="gas-list">{['mq4','mq7','mq135','mq2'].map(key => <div key={key}>
          <span>{sensors[key]}</span><strong>{number(s.averages[key])}</strong></div>)}</div>
      </Panel>
    </div>
    <Panel title="Recent missions" action={<Link className="button secondary" to="/flights">View flights</Link>}>
      {s.recent.length ? <MissionTable records={s.recent}/> : <p>Import a CSV to start tracking missions.</p>}
    </Panel>
  </>}</State>
}
