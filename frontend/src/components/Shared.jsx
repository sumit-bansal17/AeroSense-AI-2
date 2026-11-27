import React from 'react'
import { AlertCircle, Download, RadioTower } from 'lucide-react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from 'recharts'
import { base, colors, date, number, sensors } from '../services/api'
import { useRequest } from '../hooks/useRequest'

export function Notice({ error, children }) {
  return <div role={error ? 'alert' : 'status'} className={error ? 'notice error' : 'notice'}>
    {error ? <AlertCircle size={17} /> : <RadioTower size={17} />}{children}
  </div>
}

export function State({ result, children, empty = 'No records to display.' }) {
  if (result.loading) return <Notice>Loading telemetry…</Notice>
  if (result.error) return <Notice error>{result.error}</Notice>
  if (!result.data || (Array.isArray(result.data) && !result.data.length)) return <Notice>{empty}</Notice>
  return children(result.data)
}

export function Panel({ title, description, children, action, className = '' }) {
  return <section className={'panel ' + className}>
    {(title || action) && <div className="panel-heading"><div>{title && <h2>{title}</h2>}
      {description && <p>{description}</p>}</div>{action}</div>}{children}
  </section>
}

export function Field({ label, children }) {
  return <label className="field"><span>{label}</span>{children}</label>
}

export function SensorPicker({ value, onChange, choices = Object.keys(sensors) }) {
  return <Field label="Sensor"><select value={value} onChange={e => onChange(e.target.value)}>
    {choices.map(key => <option key={key} value={key}>{sensors[key]}</option>)}
  </select></Field>
}

export function FlightPicker({ value, onChange }) {
  const result = useRequest('/flights', { limit: 1000 })
  return <><Field label="Mission"><select value={value} onChange={e => onChange(e.target.value)}>
    <option value="">{result.loading ? 'Loading missions…' : 'Select a mission'}</option>
    {result.data?.items.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}
  </select></Field>{result.error && <Notice error>{result.error}</Notice>}</>
}

export function MultiPicker({ value, onChange }) {
  const result = useRequest('/flights', { limit: 1000 })
  return <Field label="Missions (select up to 40)"><select multiple size={5} value={value}
    onChange={e => onChange([...e.target.selectedOptions].slice(0, 40).map(o => o.value))}>
    {result.data?.items.map(f => <option key={f.id} value={f.id}>{f.name}</option>)}
  </select>{result.error && <span role="alert">{result.error}</span>}
    <small>{result.loading ? 'Loading missions…' : 'Use Ctrl or Command to select multiple missions.'}</small>
  </Field>
}

export function DownloadLink({ path, children }) {
  return <a className="button secondary" href={base + path} download><Download size={16} />{children}</a>
}

export function Trend({ data, lines, xKey, xFormat, numeric = false }) {
  if (!data.length) return <Notice>No data for this selection.</Notice>
  return <div className="chart"><ResponsiveContainer width="100%" height="100%">
    <LineChart data={data} margin={{ top: 12, right: 20, left: -14, bottom: 0 }}>
      <CartesianGrid stroke="#e4eaf1" vertical={false} strokeDasharray="4 5" />
      <XAxis dataKey={xKey} type={numeric ? 'number' : 'category'}
        domain={numeric ? ['dataMin', 'dataMax'] : undefined} tickFormatter={xFormat}
        tick={{ fill: '#66758a', fontSize: 12 }} axisLine={false} tickLine={false} minTickGap={25} />
      <YAxis tick={{ fill: '#66758a', fontSize: 12 }} axisLine={false} tickLine={false} width={59} />
      <Tooltip labelFormatter={xFormat} formatter={v => number(v, 3)}
        contentStyle={{ background: '#fff', border: '1px solid #dce4ed', borderRadius: 8, boxShadow: '0 4px 14px #17233814' }} />
      {lines.length > 1 && <Legend wrapperStyle={{ fontSize: 12, paddingTop: 10 }} />}
      {lines.map(([key, label], i) => <Line key={key} dataKey={key} name={label}
        stroke={colors[i % colors.length]} isAnimationActive={false} connectNulls
        strokeWidth={2} dot={false} activeDot={{ r: 4 }} />)}
    </LineChart>
  </ResponsiveContainer></div>
}

export function Statistics({ stats }) {
  const entries = Object.entries(stats)
  if (!entries.length) return <Notice>No valid readings in this selection.</Notice>
  return <div className="table-wrap"><table><thead><tr>
    <th>Sensor</th><th>Minimum</th><th>Maximum</th><th>Mean</th><th>Readings</th>
  </tr></thead><tbody>{entries.map(([key, s]) => <tr key={key}>
    <td>{sensors[key]}</td><td>{number(s.min, 2)}</td><td>{number(s.max, 2)}</td>
    <td>{number(s.mean, 2)}</td><td>{number(s.count, 0)}</td>
  </tr>)}</tbody></table></div>
}

export function MissionTable({ records, renderActions }) {
  return <div className="table-wrap"><table><thead><tr>
    <th>Mission</th><th>Location</th><th>Started</th><th>Readings</th><th>Distance</th>{renderActions && <th>Actions</th>}
  </tr></thead><tbody>{records.map(f => <tr key={f.id}><td><strong>{f.name}</strong>
    {f.synthetic && <small className="block">Synthetic telemetry</small>}</td><td>{f.location}</td>
    <td>{date(f.started_at)}</td><td>{number(f.count, 0)}</td><td>{number(f.distance_km, 2)} km</td>
    {renderActions && <td>{renderActions(f)}</td>}</tr>)}</tbody></table></div>
}
