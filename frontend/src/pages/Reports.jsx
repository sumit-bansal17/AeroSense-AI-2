import React, { useState } from 'react'
import { Link } from 'react-router-dom'
import { DownloadLink, FlightPicker, Panel, State } from '../components/Shared'
import { useRequest } from '../hooks/useRequest'
import { date, number, sensors } from '../services/api'

export default function Reports() {
  const [flight, setFlight] = useState('')
  const [offset, setOffset] = useState(0)
  const forecasts = useRequest('/ml/predictions', { flight_id: flight || undefined, offset, limit: 20 })
  return <>
    <Panel title="Mission exports" description="Download a mission report or its cleaned telemetry.">
      <FlightPicker value={flight} onChange={value => { setFlight(value); setOffset(0) }}/>
      {flight && <div className="actions">
        <DownloadLink path={'/reports/flight/' + flight + '/pdf'}>Mission PDF</DownloadLink>
        <DownloadLink path={'/reports/flight/' + flight + '/csv'}>Telemetry CSV</DownloadLink>
      </div>}
    </Panel>
    <Panel title="Environmental analysis" description="Statistics, trends, and threshold events for the five latest flights.">
      <DownloadLink path="/reports/environment/pdf">Environmental PDF</DownloadLink>
    </Panel>
    <Panel title="Model performance" description="Held-out metrics and persistence baseline across all trained configurations.">
      <DownloadLink path="/reports/models/pdf">Model performance PDF</DownloadLink>
    </Panel>
    <Panel title="Prediction exports" description="Download saved forecasts for the selected mission, or all missions when none is selected."
      action={<Link className="button secondary" to="/predictions">Open Prediction Studio</Link>}>
      <State result={forecasts} empty="No saved forecasts for this selection.">{items =>
        <div className="table-wrap"><table><thead><tr><th>Mission</th><th>Target</th><th>Horizon</th>
          <th>Forecast time</th><th>Value</th><th>Export</th></tr></thead><tbody>
          {items.map(item => <tr key={item.id}><td>{item.flight}</td><td>{sensors[item.target]}</td>
            <td>{item.horizon} min</td><td>{date(item.timestamp)}</td><td>{number(item.predicted, 3)}</td>
            <td><DownloadLink path={'/reports/predictions/' + item.id + '/csv'}>CSV</DownloadLink></td>
          </tr>)}
        </tbody></table></div>}</State>
      {(offset > 0 || forecasts.data?.length === 20) && <div className="actions">
        <button className="secondary" disabled={!offset || forecasts.loading} onClick={() => setOffset(v => v-20)}>Previous</button>
        <button className="secondary" disabled={forecasts.data?.length !== 20} onClick={() => setOffset(v => v+20)}>Next</button>
      </div>}
    </Panel>
  </>
}
