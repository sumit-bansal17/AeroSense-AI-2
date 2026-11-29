import axios from 'axios'

const configuredBase = import.meta.env.VITE_API_URL?.trim().replace(/\/+$/, '')
const apiBase = configuredBase?.replace(/\/api\/v1$/i, '')
export const base = apiBase ? `${apiBase}/api/v1` : '/api/v1'
export const api = axios.create({ baseURL: base, paramsSerializer: { indexes: null } })
export const get = (path, params, signal) => api.get(path, { params, signal }).then(r => r.data)
export const errorText = error => typeof error?.response?.data?.detail === 'string'
  ? error.response.data.detail : error.message
export const fileForm = (file, values = {}) => {
  const form = new FormData()
  form.append('file', file)
  for (const [name, value] of Object.entries(values)) form.append(name, value)
  return form
}
export const sensors = {
  mq4: 'MQ-4 · Methane response', mq7: 'MQ-7 · CO response', mq135: 'MQ-135 · Air quality response',
  mq2: 'MQ-2 · Combustible response', temperature: 'Temperature (°C)', humidity: 'Humidity (%)',
  pressure: 'Pressure (hPa)', altitude: 'Altitude (m)', iaq: 'Simulated IAQ', eco2: 'Estimated CO₂ (ppm)',
  bvoc: 'Estimated BVOC (mg/m³)', object_temperature: 'Object temperature (°C)', battery_level: 'Battery (%)',
}
export const algorithms = { linear: 'Linear Regression', forest: 'Random Forest', xgboost: 'XGBoost' }
export const colors = ['#07866d', '#1685a5', '#8062c7', '#bf791f', '#bd5571', '#628f29']
export const number = (value, precision = 1) => value == null ? '—'
  : new Intl.NumberFormat(undefined, { maximumFractionDigits: precision }).format(value)
export const date = value => value ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '—'
