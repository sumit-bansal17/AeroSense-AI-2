import React, { useState } from 'react'
import { Field, MultiPicker, Notice, Panel, SensorPicker, State, Statistics, Trend } from '../components/Shared'
import { useRequest } from '../hooks/useRequest'
import { date, number, sensors } from '../services/api'

export default function Analytics() {
  const [ids, setIds] = useState([])
  const [sensor, setSensor] = useState('mq135')
  const [mode, setMode] = useState('relative')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const result = useRequest(ids.length ? '/analytics/combined' : null, {
    ids, sensor, mode, start: start ? new Date(start).toISOString() : undefined,
    end: end ? new Date(end).toISOString() : undefined,
  })
  return <>
    <Panel title="Compare flights"><div className="controls">
      <MultiPicker value={ids} onChange={setIds}/>
      <div className="controls">
        <SensorPicker value={sensor} onChange={setSensor}/>
        <Field label="Time alignment"><select value={mode} onChange={e => setMode(e.target.value)}>
          <option value="relative">Relative flight time</option><option value="actual">Actual timestamp</option>
        </select></Field>
        <Field label="Start (local time)"><input type="datetime-local" value={start} onChange={e => setStart(e.target.value)}/></Field>
        <Field label="End (local time)"><input type="datetime-local" value={end} onChange={e => setEnd(e.target.value)}/></Field>
      </div>
    </div></Panel>
    {!ids.length ? <Notice>Select one or more missions to compare their readings.</Notice> :
      <State result={result}>{data => {
        const rows = new Map()
        for (const s of data.series) for (const point of s.points) {
          const x = data.mode === 'actual' ? Date.parse(point.timestamp) : point.elapsed_seconds
          if (!rows.has(x)) rows.set(x, { x })
          rows.get(x)[s.id] = point.value
        }
        const keys = Object.keys(data.correlation)
        return <>
          <Panel title={sensors[sensor]}><Trend numeric xKey="x" data={[...rows.values()].sort((a,b) => a.x-b.x)}
            lines={data.series.map(s => [s.id, s.name])}
            xFormat={data.mode === 'actual' ? v => date(v) : v => number(v/60) + ' min'}/></Panel>
          <Panel title="Sensor statistics"><Statistics stats={data.statistics}/></Panel>
          <Panel title="Sensor correlation" description="Pearson r across valid paired readings">
            <div className="table-wrap"><table className="heatmap"><thead><tr><th>Sensor</th>
              {keys.map(k => <th key={k} title={sensors[k]}>{k}</th>)}</tr></thead><tbody>
              {keys.map(k => <tr key={k}><th title={sensors[k]}>{k}</th>{keys.map(j => {
                const r = data.correlation[k][j]
                return <td key={j} style={{ background: r == null ? undefined :
                  r >= 0 ? 'rgba(33, 186, 139, ' + Math.abs(r)*.56 + ')' : 'rgba(127, 92, 241, ' + Math.abs(r)*.6 + ')' }}>
                  {number(r, 2)}</td>
              })}</tr>)}
            </tbody></table></div>
          </Panel>
        </>
      }}</State>}
  </>
}
