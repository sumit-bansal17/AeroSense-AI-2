import React, { useState } from 'react'
import { Field, Notice, Panel, SensorPicker, State } from '../components/Shared'
import { useRequest } from '../hooks/useRequest'
import { api, date, errorText, number, sensors } from '../services/api'

function Threshold({ config, onSave }) {
  const [warning, setWarning] = useState(config.warning)
  const [critical, setCritical] = useState(config.critical)
  const [state, setState] = useState({})
  async function submit(event) {
    event.preventDefault()
    setState({ busy: true })
    try {
      await api.put('/alerts/configs/' + config.sensor, { warning: Number(warning), critical: Number(critical) })
      setState({ message: 'Threshold updated.' })
      onSave()
    } catch (error) { setState({ error: errorText(error) }) }
  }
  return <form className="threshold" onSubmit={submit}>
    <strong>{sensors[config.sensor]}</strong>
    <Field label="Warning"><input required type="number" step="any" value={warning} onChange={e => setWarning(e.target.value)}/></Field>
    <Field label="Critical"><input required type="number" step="any" value={critical} onChange={e => setCritical(e.target.value)}/></Field>
    <button className="secondary" disabled={state.busy}>{state.busy ? 'Saving…' : 'Save thresholds'}</button>
    {state.error && <Notice error>{state.error}</Notice>}{state.message && <small role="status">{state.message}</small>}
  </form>
}

export default function Alerts() {
  const [level, setLevel] = useState('')
  const [sensor, setSensor] = useState('mq135')
  const [revision, setRevision] = useState(0)
  const [offset, setOffset] = useState(0)
  const configs = useRequest('/alerts/configs')
  const events = useRequest('/alerts/recent', { level: level || undefined, sensor, offset, limit: 25 }, revision)
  return <>
    <Notice>These thresholds are for education and analysis. They are not certified industrial safety recommendations.</Notice>
    <Panel title="Reading status">
      <div className="controls">
        <Field label="Level"><select value={level} onChange={e => { setLevel(e.target.value); setOffset(0) }}>
          <option value="">Warnings and critical</option><option value="normal">Normal</option>
          <option value="warning">Warning</option><option value="critical">Critical</option>
        </select></Field>
        {level === 'normal' && <SensorPicker value={sensor} choices={configs.data?.map(c => c.sensor) || ['mq135']}
          onChange={v => { setSensor(v); setOffset(0) }}/>}
      </div>
      <State result={events}>{({items}) => <>
        {items.length ? <div className="table-wrap"><table><thead><tr><th>Level</th><th>Sensor</th><th>Value</th>
          <th>Mission</th><th>Time</th><th>Location</th></tr></thead><tbody>
          {items.map(r => <tr key={r.id}><td><span className={'pill ' + r.level}>{r.level}</span></td>
            <td>{sensors[r.sensor]}</td><td>{number(r.value, 2)}</td><td>{r.flight}</td><td>{date(r.timestamp)}</td>
            <td>{number(r.latitude, 5)}, {number(r.longitude, 5)}</td></tr>)}</tbody></table></div>
          : <Notice>No readings match the current filters.</Notice>}
        <div className="actions"><button className="secondary" disabled={!offset} onClick={() => setOffset(n => n-25)}>Previous</button>
          <button className="secondary" disabled={items.length < 25} onClick={() => setOffset(n => n+25)}>Next</button></div>
      </>}</State>
    </Panel>
    <Panel title="Demonstration thresholds" description="Saving a threshold recomputes historical alert levels for that sensor.">
      <State result={configs}>{data => <div className="thresholds">{data.map(c =>
        <Threshold config={c} key={c.sensor} onSave={() => { setOffset(0); setRevision(n => n+1) }}/>)}</div>}</State>
    </Panel>
  </>
}
