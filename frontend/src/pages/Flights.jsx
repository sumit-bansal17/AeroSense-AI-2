import React, { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { DownloadLink, Field, MissionTable, Notice, Panel, State, Statistics } from '../components/Shared'
import { api, date, errorText, fileForm, number } from '../services/api'
import { useRequest } from '../hooks/useRequest'

const sampleFlights = [
  ['flight_001.csv', 'Indiranagar morning patrol', 'Indiranagar'],
  ['flight_002.csv', 'Peenya morning patrol', 'Peenya'],
  ['flight_003.csv', 'Silk Board morning patrol', 'Silk Board'],
  ['flight_004.csv', 'Hesaraghatta morning patrol', 'Hesaraghatta'],
  ['flight_005.csv', 'Cubbon Park morning patrol', 'Cubbon Park'],
  ['flight_006.csv', 'Indiranagar afternoon patrol', 'Indiranagar'],
  ['flight_007.csv', 'Peenya afternoon patrol', 'Peenya'],
  ['flight_008.csv', 'Silk Board afternoon patrol', 'Silk Board'],
  ['flight_009.csv', 'Hesaraghatta afternoon patrol', 'Hesaraghatta'],
  ['flight_010.csv', 'Cubbon Park afternoon patrol', 'Cubbon Park'],
  ['flight_011.csv', 'Indiranagar evening patrol', 'Indiranagar'],
  ['flight_012.csv', 'Peenya evening patrol', 'Peenya'],
  ['flight_013.csv', 'Silk Board evening patrol', 'Silk Board'],
  ['flight_014.csv', 'Hesaraghatta evening patrol', 'Hesaraghatta'],
  ['flight_015.csv', 'Cubbon Park evening patrol', 'Cubbon Park'],
  ['flight_016.csv', 'Indiranagar morning patrol', 'Indiranagar'],
  ['flight_017.csv', 'Peenya morning patrol', 'Peenya'],
  ['flight_018.csv', 'Silk Board morning patrol', 'Silk Board'],
  ['flight_019.csv', 'Hesaraghatta morning patrol', 'Hesaraghatta'],
  ['flight_020.csv', 'Cubbon Park morning patrol', 'Cubbon Park'],
  ['flight_021.csv', 'Indiranagar afternoon patrol', 'Indiranagar'],
  ['flight_022.csv', 'Peenya afternoon patrol', 'Peenya'],
  ['flight_023.csv', 'Silk Board afternoon patrol', 'Silk Board'],
  ['flight_024.csv', 'Hesaraghatta afternoon patrol', 'Hesaraghatta'],
  ['flight_025.csv', 'Cubbon Park afternoon patrol', 'Cubbon Park'],
  ['flight_026.csv', 'Indiranagar evening patrol', 'Indiranagar'],
  ['flight_027.csv', 'Peenya evening patrol', 'Peenya'],
  ['flight_028.csv', 'Silk Board evening patrol', 'Silk Board'],
  ['flight_029.csv', 'Hesaraghatta evening patrol', 'Hesaraghatta'],
  ['flight_030.csv', 'Cubbon Park evening patrol', 'Cubbon Park'],
  ['flight_031.csv', 'Indiranagar morning patrol', 'Indiranagar'],
  ['flight_032.csv', 'Peenya morning patrol', 'Peenya'],
  ['flight_033.csv', 'Silk Board morning patrol', 'Silk Board'],
  ['flight_034.csv', 'Hesaraghatta morning patrol', 'Hesaraghatta'],
  ['flight_035.csv', 'Cubbon Park morning patrol', 'Cubbon Park'],
  ['flight_036.csv', 'Indiranagar afternoon patrol', 'Indiranagar'],
].map(([file, name, location]) => ({ file, name, location }))

export function Flights() {
  const [file, setFile] = useState()
  const [files, setFiles] = useState([])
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
  const [sampleProgress, setSampleProgress] = useState()
  const [batchProgress, setBatchProgress] = useState()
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

  async function importSelectedFiles() {
    setBusy(true)
    setMessage(undefined)
    setBatchProgress({ done: 0, total: files.length })
    let imported = 0
    let existing = 0
    let failure
    for (let i = 0; i < files.length; i++) {
      const selected = files[i]
      try {
        await api.post('/flights/upload', fileForm(selected, {
          name: selected.name.replace(/\.csv$/i, '').replace(/[_-]+/g, ' '),
          location: location || 'Unspecified', synthetic,
        }))
        imported++
      } catch (error) {
        if (error.response?.status === 409) existing++
        else {
          failure = selected.name + ': ' + errorText(error)
          setBatchProgress({ done: i + 1, total: files.length })
          break
        }
      }
      setBatchProgress({ done: i + 1, total: files.length })
    }
    if (imported || existing) {
      setRevision(n => n + 1)
      setOffset(0)
    }
    setMessage({ error: Boolean(failure), text: failure
      ? `Imported ${imported}; ${existing} already present. Stopped at ${failure}`
      : `Imported ${imported} CSVs; skipped ${existing} already in the archive.` })
    setBusy(false)
  }

  async function importAllSamples() {
    setBusy(true)
    setSampleMessage(undefined)
    setSampleProgress({ done: 0, total: sampleFlights.length })
    let imported = 0
    let existing = 0
    let failure
    for (let i = 0; i < sampleFlights.length; i++) {
      const sample = sampleFlights[i]
      try {
        const response = await fetch('/samples/' + sample.file)
        if (!response.ok) throw new Error('Could not load ' + sample.file)
        const file = new File([await response.blob()], sample.file, { type: 'text/csv' })
        await api.post('/flights/upload', fileForm(file, {
          name: sample.name, location: sample.location, synthetic: 'true',
        }))
        imported++
      } catch (error) {
        if (error.response?.status === 409) existing++
        else {
          failure = sample.name + ': ' + errorText(error)
          setSampleProgress({ done: i + 1, total: sampleFlights.length })
          break
        }
      }
      setSampleProgress({ done: i + 1, total: sampleFlights.length })
    }
    if (imported || existing) {
      setRevision(n => n + 1)
      setOffset(0)
    }
    setSampleMessage({ error: Boolean(failure), text: failure
      ? `Imported ${imported}; ${existing} already present. Stopped at ${failure}`
      : `Imported ${imported} missions; skipped ${existing} already in the archive.` })
    setBusy(false)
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
    <Panel title="Import telemetry" description="Choose one UTF-8 CSV to preview, or select multiple CSVs to import them together. Each file can be up to 12 MiB.">
      <div className="controls">
        <Field label="Telemetry CSV files"><input type="file" accept=".csv,text/csv" multiple disabled={busy}
          onChange={e => {
            const selected = Array.from(e.target.files || [])
            setFiles(selected); setFile(selected[0]); setPreview(undefined); setMessage(undefined); setBatchProgress(undefined)
          }} /></Field>
        <Field label="Mission name"><input value={name} maxLength={150} onChange={e => setName(e.target.value)} /></Field>
        <Field label="Location"><input value={location} maxLength={150} onChange={e => setLocation(e.target.value)} /></Field>
        <label className="check"><input type="checkbox" checked={synthetic} onChange={e => setSynthetic(e.target.checked)} /> Synthetic flight</label>
      </div>
      <div className="actions">
        <button className="secondary" disabled={!file || files.length !== 1 || busy} onClick={() => submit(false)}>Preview CSV</button>
        <button disabled={!preview || !!preview.duplicate || busy} onClick={() => submit(true)}>Import flight</button>
        <button className="secondary" disabled={files.length < 2 || busy} onClick={importSelectedFiles}>
          Import {files.length} selected CSVs
        </button>
        {batchProgress && <span>{batchProgress.done} / {batchProgress.total} processed</span>}
      </div>
      {busy && <Notice>Processing request…</Notice>}
      {message && <Notice error={message.error}>{message.text}</Notice>}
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
        <button disabled={busy} onClick={importAllSamples}>Import all {sampleFlights.length} missions</button>
        {sampleProgress && <span>{sampleProgress.done} / {sampleProgress.total} processed</span>}
      </div>
      {sampleMessage && <Notice error={sampleMessage.error}>{sampleMessage.text}</Notice>}
      <details>
        <summary>Browse and download individual mission CSVs</summary>
        <div className="actions">
          {sampleFlights.map(sample => <a className="button secondary" key={sample.file}
            href={'/samples/' + sample.file} download>{sample.name} · CSV</a>)}
        </div>
      </details>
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
