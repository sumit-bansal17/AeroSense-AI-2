import { useEffect, useState } from 'react'
import { errorText, get } from '../services/api'

export function useRequest(path, params, revision = 0) {
  const [result, setResult] = useState({ loading: Boolean(path) })
  const key = JSON.stringify(params)
  useEffect(() => {
    if (!path) {
      setResult({ loading: false })
      return
    }
    const controller = new AbortController()
    setResult({ loading: true })
    get(path, key ? JSON.parse(key) : undefined, controller.signal)
      .then(data => setResult({ data, loading: false }))
      .catch(error => {
        if (!controller.signal.aborted) setResult({ error: errorText(error), loading: false })
      })
    return () => controller.abort()
  }, [path, key, revision])
  return result
}
