import React, { useEffect, useState } from 'react'
import { divIcon } from 'leaflet'
import { CircleMarker, MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from 'react-leaflet'
import { MultiPicker, Notice, Panel, SensorPicker, State } from '../components/Shared'
import { useRequest } from '../hooks/useRequest'
import { colors, date, number, sensors } from '../services/api'

const coordinates = p => [p.latitude, p.longitude]

function direction(p, next, color) {
  const east = (next.longitude-p.longitude) * Math.cos(p.latitude*Math.PI/180)
  const north = next.latitude-p.latitude
  const degrees = Math.round(Math.atan2(-north, east)*180/Math.PI)
  return divIcon({
    className: 'flight-direction',
    html: '<span style="color:' + color + ';transform:rotate(' + degrees + 'deg)">➤</span>',
    iconSize: [16,16], iconAnchor: [8,8],
  })
}

function Fit({ groups }) {
  const map = useMap()
  useEffect(() => {
    const points = groups.flatMap(g => g.route.map(coordinates))
    if (points.length) map.fitBounds(points, { padding: [42,42], maxZoom: 17, animate: false })
  }, [map, groups])
  return null
}

function MapView({ groups, sensor }) {
  const [tileError, setTileError] = useState(false)
  const [showTiles, setShowTiles] = useState(true)
  const popup = (p, label) => <Popup><strong>{label}</strong><br/>{date(p.timestamp)}
    <br/>{number(p.latitude, 6)}, {number(p.longitude, 6)}
    {Object.keys(sensors).filter(key => p[key] != null).map(key =>
      <div key={key}>{sensors[key]} · {number(p[key], 2)}</div>)}</Popup>
  return <>
    <div className="actions"><label className="check">
      <input type="checkbox" checked={showTiles} onChange={e => {
        setShowTiles(e.target.checked)
        setTileError(false)
      }}/> Show OpenStreetMap base map
    </label></div>
    {showTiles && tileError && <Notice>Map tiles are unavailable. Flight routes and telemetry remain visible.</Notice>}
    <MapContainer center={[12.97, 77.59]} zoom={12} scrollWheelZoom={false}
      zoomAnimation={false} fadeAnimation={false} markerZoomAnimation={false} className="map">
      {showTiles && <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution={'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}
        eventHandlers={{ tileerror: () => setTileError(true) }} />}
      <Fit groups={groups}/>
      {groups.map((group, i) => {
        const path = group.route.map(coordinates)
        const color = colors[i % colors.length]
        return <React.Fragment key={group.id}>
          <Polyline positions={path} pathOptions={{ color, weight: 3 }} />
          {group.route.map((p, index) => {
            if (index !== 0 && index !== group.route.length-1 && index % Math.max(1, Math.floor(path.length/5))) return null
            const label = index === 0 ? 'Start' : index === path.length-1 ? 'Finish' : 'Waypoint ' + (index+1)
            if (index > 0 && index < path.length-1) return <Marker key={p.timestamp} position={coordinates(p)}
              icon={direction(p, group.route[index+1], color)} title={group.name + ' · ' + label}>
              {popup(p, group.name + ' · ' + label)}
            </Marker>
            return <CircleMarker key={p.timestamp} center={coordinates(p)} radius={index === 0 ? 7 : 5}
              pathOptions={{color, fillColor: color, fillOpacity: .9}}>{popup(p, group.name + ' · ' + label)}</CircleMarker>
          })}
          {group.hotspots.map(p => <CircleMarker key={'hot-' + p.timestamp} center={coordinates(p)} radius={6}
            pathOptions={{color: p.level === 'critical' ? '#fe5373' : '#ffbe57', fillOpacity: .75}}>
            {popup(p, group.name + ' · ' + p.level + ' ' + sensor.toUpperCase())}</CircleMarker>)}
        </React.Fragment>
      })}
    </MapContainer>
    <div className="route-legend">{groups.map((g,i) => <span key={g.id}><i style={{ background: colors[i % colors.length] }}/>{g.name}</span>)}</div>
  </>
}

export default function FlightMap() {
  const [ids, setIds] = useState([])
  const [sensor, setSensor] = useState('mq135')
  const missions = useRequest('/flights', { limit: 1000 })
  const configs = useRequest('/alerts/configs')
  const result = useRequest(ids.length ? '/gps/combined' : null, { ids, sensor })
  return <Panel title="Flight routes" description="Arrows show flight direction. Amber marks warnings and red marks critical readings.">
    <div className="controls"><MultiPicker value={ids} onChange={setIds}/>
      <SensorPicker value={sensor} onChange={setSensor} choices={configs.data?.map(c => c.sensor) || ['mq135']}/></div>
    <div className="actions">
      <button className="secondary" disabled={!missions.data?.items.length}
        onClick={() => setIds(missions.data.items.map(flight => flight.id))}>Show all missions</button>
      <button className="secondary" disabled={!ids.length} onClick={() => setIds([])}>Clear selection</button>
      {missions.loading && <span>Loading missions…</span>}
      {missions.error && <Notice error>{missions.error}</Notice>}
    </div>
    {ids.length ? <State result={result}>{groups => <MapView groups={groups} sensor={sensor}/>}</State>
      : <Notice>Select missions to display their routes.</Notice>}
  </Panel>
}
