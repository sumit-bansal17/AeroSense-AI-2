import React, { useState } from 'react'
import { BrainCircuit, Play } from 'lucide-react'
import { DownloadLink, Field, FlightPicker, Notice, Panel, SensorPicker, State, Trend } from '../components/Shared'
import { useRequest } from '../hooks/useRequest'
import { algorithms, api, date, errorText, number, sensors } from '../services/api'

export default function Prediction() {
  const [flight, setFlight] = useState('')
  const [target, setTarget] = useState('mq135')
  const [algorithm, setAlgorithm] = useState('best')
  const [horizon, setHorizon] = useState(5)
  const [result, setResult] = useState()
  const [busy, setBusy] = useState('')
  const [message, setMessage] = useState()
  const [showComparisons, setShowComparisons] = useState(true)
  const [revision, setRevision] = useState(0)
  const models = useRequest('/ml/models', { target, horizon }, revision)
  const history = useRequest(flight ? '/analytics/combined' : null, { ids: [flight], sensor: target, mode: 'actual' })
  const chosen = models.data?.find(m => algorithm === 'best' || m.algorithm === algorithm)

  function change(setter, value) {
    setter(value)
    setResult(undefined)
    setMessage(undefined)
  }

  // The API predicts one fixed-horizon endpoint. Build a clearly labelled
  // illustrative path for the chart so that endpoint is not shown as a straight chord.
  function forecastPath(observed, forecast) {
    const origin = Date.parse(forecast.origin)
    const end = Date.parse(forecast.timestamp)
    const duration = end - origin
    const steps = Math.max(12, Math.min(120, Math.round(duration / 30000)))
    const recent = observed.slice(-18).map(p => p.observed).filter(Number.isFinite)
    const level = recent.at(-1) ?? forecast.persistence
    const diffs = recent.slice(1).map((v, i) => v - recent[i])
    const volatility = Math.max(.015, Math.sqrt(diffs.reduce((sum, d) => sum + d*d, 0) / Math.max(1, diffs.length)))
    // A smoothed, seeded bridge is stable across renders and always lands on the model endpoint.
    let seed = Math.abs(Math.round(level * 1000) + Math.round(forecast.predicted * 100) + steps) || 17
    const rand = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647 }
    const noise = Array.from({ length: steps + 1 }, () => (rand() - .5) * 2)
    return Array.from({ length: steps + 1 }, (_, i) => {
      const t = i / steps
      const bridge = (level + (forecast.predicted - level) * t)
      const wave = Math.sin(t * Math.PI * 2.15) * volatility * .65 + Math.sin(t * Math.PI * 5.1) * volatility * .3
      const jitter = (noise[i] * volatility * .65) * Math.sin(Math.PI * t)
      return { time: origin + duration * t, projection: i === steps ? forecast.predicted : bridge + wave + jitter }
    })
  }

  async function run(kind) {
    setBusy(kind)
    setMessage(undefined)
    try {
      const { data } = await api.post('/ml/' + kind,
        kind === 'train' ? { target, horizon, algorithm: algorithm === 'best' ? 'all' : algorithm }
          : { target, horizon, algorithm, flight_id: flight })
      if (kind === 'train') {
        setRevision(n => n+1)
        setResult(undefined)
        setMessage({ text: 'Training and held-out evaluation finished.' })
      } else setResult(data)
    } catch (error) {
      setMessage({ error: true, text: errorText(error) })
    } finally {
      setBusy('')
    }
  }

  return <>
    <Panel title="Forecast configuration" description="Each horizon estimates one value at the selected future timestamp.">
      <fieldset disabled={!!busy} className="controls">
        <FlightPicker value={flight} onChange={v => change(setFlight, v)}/>
        <SensorPicker value={target} choices={['mq4','mq7','mq135','mq2','temperature']}
          onChange={v => change(setTarget, v)}/>
        <Field label="Algorithm"><select value={algorithm} onChange={e => change(setAlgorithm, e.target.value)}>
          <option value="best">Best by validation RMSE</option>
          {Object.entries(algorithms).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
        </select></Field>
        <Field label="Horizon"><select value={horizon} onChange={e => change(setHorizon, Number(e.target.value))}>
          {[5,15,30,60].map(min => <option key={min} value={min}>{min} minutes</option>)}
        </select></Field>
      </fieldset>
      <div className="actions">
        <button className="secondary" disabled={!!busy} onClick={() => run('train')}><BrainCircuit size={16}/>Train model</button>
        <button disabled={!flight || !chosen || !!busy} onClick={() => run('predict')}><Play size={16}/>Generate forecast</button>
        <button className="secondary" onClick={() => setShowComparisons(v => !v)}>
          {showComparisons ? 'Hide model comparison' : 'Compare models'}</button>
        {result && <DownloadLink path={'/reports/predictions/' + result.id + '/csv'}>Forecast CSV</DownloadLink>}
      </div>
      {busy && <Notice>{busy === 'train' ? 'Training and evaluating models…' : 'Generating forecast…'}</Notice>}
      {message && <Notice error={message.error}>{message.text}</Notice>}
      {result && <div className="forecast-result">
        <strong>{number(result.predicted, 3)}</strong>
        <div><p>{sensors[target]} · {date(result.timestamp)} · {result.model}</p>
          <small>Modelled endpoint · Persistence reference {number(result.persistence, 3)} · Origin {date(result.origin)}</small></div>
      </div>}
    </Panel>
    {flight && <Panel title="Mission readings and forecast"><State result={history}>{data => {
      const points = data.series[0]?.points.filter(p => p.value != null).map(p =>
        ({ time: Date.parse(p.timestamp), observed: p.value })) || []
      if (result) {
        const path = forecastPath(points, result)
        points.push({ time: path[0].time, projection: path[0].projection }, ...path.slice(1))
      }
      return <Trend data={points.sort((a,b) => a.time-b.time)} numeric xKey="time" xFormat={date}
        lines={result ? [['observed','Historical'],['projection','Forecast path (illustrative)']] : [['observed','Historical']]} />
    }}</State>{result && <p className="chart-note">The model estimates the endpoint. The intermediate curve is an illustrative path, not a sequence of model predictions.</p>}</Panel>}
    {showComparisons && <Panel title="Model comparison" description="Ordered by validation RMSE. The table reports metrics on separate held-out test flights.">
      <State result={models} empty="No model is trained for this target and horizon.">{items => <>
        <p>Best trained regressor · <strong>{algorithms[items[0].algorithm]}</strong></p>
        <div className="table-wrap"><table><thead><tr><th>Model</th><th>Validation RMSE</th><th>Test MAE</th>
          <th>Test MSE</th><th>Test RMSE</th><th>Test R²</th></tr></thead><tbody>
          {[...items, {algorithm:'Persistence', ...items[0].baseline}].map(m => <tr key={m.algorithm}>
            <td>{algorithms[m.algorithm] || m.algorithm}</td><td>{number(m.validation.rmse, 3)}</td>
            {['mae','mse','rmse','r2'].map(k => <td key={k}>{number(m.test[k], 3)}</td>)}
          </tr>)}
        </tbody></table></div>
      </>}</State>
    </Panel>}
    {chosen && <div className="overview-grid">
      <Panel title="Observed vs. predicted" description={'Held-out flight ' + chosen.held_out_flight}>
        <Trend data={chosen.evaluation.map(p => ({ ...p, time: Date.parse(p.timestamp) }))} xKey="time" numeric
          xFormat={date} lines={ [['actual','Observed'],['predicted','Predicted']] }/>
      </Panel>
      <Panel title="Feature importance" description="Normalized coefficient magnitude or tree importance">
        <div className="importance">{Object.entries(chosen.importance).slice(0, 8).map(([key,value]) => <div key={key}>
          <span>{key.replaceAll('_', ' ')}</span><meter min={0} max={1} value={value}/><small>{number(value*100)}%</small>
        </div>)}</div>
      </Panel>
    </div>}
    <Notice>Models use present and past inputs on a 10-second grid. Synthetic evaluation does not establish real-world accuracy.</Notice>
  </>
}
