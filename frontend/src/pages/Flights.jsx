import React, { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DownloadLink, Field, MissionTable, Notice, Panel, State, Statistics } from '../components/Shared'
import { api, date, errorText, fileForm, number } from '../services/api'
import { useRequest } from '../hooks/useRequest'

const sampleFlights = [
  { file: 'indiranagar.csv', location: 'Indiranagar' },
  { file: 'peenya.csv', location: 'Peenya' },
  { file: 'silk-board.csv', location: 'Silk Board' },
]

export function Flights() {
  const [file, setFile] = useState()
  const [name, setName] = useState('')
  const [location, setLocation] = useState('')
  const [synthetic, setSynthetic] = useState(false)
  const [filter, setFilter] = useState('')
  const [locationFilter, setLocationFilter] = useState('')
  const [offset, setOffset] = useState(0)
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [preview, setPreview] = useState()
  const [message, setMessage] = useState()
  const [sampleMessage, setSampleMessage] = useState()
  const result = useRequest('/flights', { q: filter, location: locationFilter, limit: 12, offset }, revision)

  async function submit(importFlight) {
    setBusy(true)
    setMessage(undefined)
    try {
      const { data } = await api.post('/flights/' + (importFlight ? 'upload' : 'preview'),
        fileForm(file, importFlight ? { name, location, synthetic } : {}))
      if (importFlight) {
        setRevision(n => n+1)
        setOffset(0)
        setPreview(undefined)
        setMessage({ text: 'Flight imported.' })
      } else setPreview(data)
    } catch (error) {
      setMessage({ error: true, text: errorText(error) })
    } finally { setBusy(false) }
  }

  async function importSample(sample) {
    setBusy(true)
    setSampleMessage(undefined)
    try {
      const response = await fetch('/samples/' + sample.file)
      if (!response.ok) throw new Error('Could not load the sample CSV.')
      const file = new File([await response.blob()], sample.file, { type: 'text/csv' })
      await api.post('/flights/upload', fileForm(file, {
        name: sample.location + ' sample patrol', location: sample.location, synthetic: 'true',
      }))
      setRevision(n => n + 1)
      setOffset(0)
      setSampleMessage({ text: sample.location + ' sample flight added to the archive.' })
    } catch (error) {
      setSampleMessage({ error: true, text: error.response?.status === 409
        ? 'This sample flight is already in the archive.' : errorText(error) })
    } finally { setBusy(false) }
  }

  async function remove(flight) {
    if (!window.confirm('Delete ' + flight.name + ' and its telemetry, alerts, and forecasts?')) return
    setBusy(true)
    try {
      await api.delete('/flights/' + flight.id)
      setOffset(0)
      setRevision(n => n+1)
      setMessage({ text: 'Flight deleted.' })
    } catch (error) {
      setMessage({ error: true, text: errorText(error) })
    } finally { setBusy(false) }
  }

  return <>
    <Panel title="Import telemetry" description="Upload one UTF-8 CSV per flight, up to 12 MiB.">
      <div className="controls">
        <Field label="Telemetry CSV"><input type="file" accept=".csv,text/csv" disabled={busy}
          onChange={e => { setFile(e.target.files[0]); setPreview(undefined); setMessage(undefined) }} /></Field>
        <Field label="Mission name"><input value={name} maxLength={150} onChange={e => setName(e.target.value)} /></Field>
        <Field label="Location"><input value={location} maxLength={150} onChange={e => setLocation(e.target.value)} /></Field>
        <label className="check"><input type="checkbox" checked={synthetic} onChange={e => setSynthetic(e.target.checked)} /> Synthetic flight</label>
      </div>
      <div className="actions">
        <button className="secondary" disabled={!file || busy} onClick={() => submit(false)}>Preview CSV</button>
        <button disabled={!preview || !!preview.duplicate || busy} onClick={() => submit(true)}>Import flight</button>
      </div>
      {busy && <Notice>Processing request…</Notice>}
      {sampleMessage && <Notice error={sampleMessage.error}>{sampleMessage.text}</Notice>}
      {preview && <>
        <Notice error={Boolean(preview.duplicate)}>{preview.duplicate
          ? 'An identical CSV already exists.' : number(preview.valid_rows, 0) + ' valid rows · ' + preview.outliers + ' flagged outliers'}</Notice>
        <div className="table-wrap"><table><thead><tr><th>Timestamp</th><th>Latitude</th><th>Longitude</th>
          <th>Temperature</th><th>MQ-135</th></tr></thead>
          <tbody>{preview.preview.map(row => <tr key={row.timestamp}><td>{date(row.timestamp)}</td>
            <td>{number(row.latitude, 6)}</td><td>{number(row.longitude, 6)}</td>
            <td>{number(row.temperature, 2)}</td><td>{number(row.mq135, 2)}</td></tr>)}</tbody></table></div>
      </>}
    </Panel>
    <Panel title="Try sample flights" description="Import synthetic telemetry samples to explore the dashboard, or download a CSV to inspect its data.">
      <div className="actions">
        {sampleFlights.map(sample => <div className="actions compact" key={sample.file}>
          <button disabled={busy} onClick={() => importSample(sample)}>Import {sample.location}</button>
          <a className="button secondary" href={'/samples/' + sample.file} download>Download CSV</a>
        </div>)}
      </div>
      {message && <Notice error={message.error}>{message.text}</Notice>}
    </Panel>
    <Panel title="Flight archive">
      <div className="controls">
        <Field label="Search missions"><input value={filter} placeholder="Name or location" onChange={e => {
          setFilter(e.target.value); setOffset(0)
        }}/></Field>
        <Field label="Exact location"><input value={locationFilter} placeholder="All locations" onChange={e => {
          setLocationFilter(e.target.value); setOffset(0)
        }}/></Field>
      </div>
      <State result={result}>{data => data.items.length ? <>
        <MissionTable records={data.items} renderActions={flight => <div className="actions compact">
          <Link to={'/flights/' + flight.id}>Details</Link>
          <DownloadLink path={'/reports/flight/' + flight.id + '/csv'}>CSV</DownloadLink>
          <button className="secondary danger" disabled={busy} onClick={() => remove(flight)}>Delete</button>
        </div>} />
        <div className="actions">
          <button className="secondary" disabled={!offset} onClick={() => setOffset(n => n-12)}>Previous</button>
          <span>{offset+1}–{Math.min(offset+12, data.total)} of {data.total}</span>
          <button className="secondary" disabled={offset+12 >= data.total} onClick={() => setOffset(n => n+12)}>Next</button>
        </div></> : <Notice>No flights match this filter.</Notice>}</State>
    </Panel>
  </>
}

export function FlightDetail() {
  const { id } = useParams()
  const [offset, setOffset] = useState(0)
  const result = useRequest('/flights/' + id)
  const telemetry = useRequest('/flights/' + id + '/readings', { limit: 15, offset })
  return <State result={result}>{flight => <>
    <Panel title={flight.name} description={flight.location + ' · ' + date(flight.started_at)}
      action={<DownloadLink path={'/reports/flight/' + id + '/pdf'}>Mission PDF</DownloadLink>}>
      <p>{number(flight.count, 0)} readings · {number(flight.distance_km, 2)} km · {number(flight.duration_seconds/60)} minutes</p>
      <Statistics stats={flight.statistics}/>
    </Panel>
    <Panel title="Recorded telemetry"><State result={telemetry}>{data => <>
      <div className="table-wrap"><table><thead><tr><th>Timestamp</th><th>Altitude (m)</th><th>Temperature (°C)</th>
        <th>MQ-135</th><th>Battery (%)</th><th>Outlier</th></tr></thead><tbody>
        {data.items.map(row => <tr key={row.id}><td>{date(row.timestamp)}</td><td>{number(row.altitude)}</td>
          <td>{number(row.temperature)}</td><td>{number(row.mq135)}</td><td>{number(row.battery_level)}</td>
          <td>{row.outlier ? 'Flagged' : '—'}</td></tr>)}
      </tbody></table></div>
      <div className="actions"><button disabled={!offset} onClick={() => setOffset(n => n-15)}>Previous</button>
        <button disabled={offset+15 >= data.total} onClick={() => setOffset(n => n+15)}>Next</button></div>
    </>}</State></Panel>
  </>}</State>
}
