import { useEffect, useState } from 'react'
import { fetchAsset } from '../services/analysisApi.js'

export default function useProtectedAsset(path) {
  const [asset, setAsset] = useState({ path: '', url: '', error: '' })

  useEffect(() => {
    let active = true
    let objectUrl = ''
    if (!path) return undefined
    fetchAsset(path)
      .then((blob) => {
        if (!active) return
        objectUrl = URL.createObjectURL(blob)
        setAsset({ path, url: objectUrl, error: '' })
      })
      .catch((requestError) => {
        if (active) setAsset({ path, url: '', error: requestError.message })
      })
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [path])

  return asset.path === path ? asset : { path, url: '', error: '' }
}
