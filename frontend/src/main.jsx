import React, { useState, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import './style.css'

async function api(path, body, signal) {
  const response = await fetch('/api/' + path, {
    signal,
    ...(body && {method: 'POST', headers: {'Content-Type': 'application/json', 'X-App': 'chat'},
      body: JSON.stringify(body)})
  })
  const result = await response.json()
  if (!response.ok) throw Object.assign(new Error(result.detail || 'Please try again.'), {status: response.status})
  return result
}

function App() {
  const [mode, setMode] = useState('signin')
  const [user, setUser] = useState(null)
  const [username, setUsername] = useState('')
  const [busy, setBusy] = useState(true)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [check, setCheck] = useState(null)
  const signup = mode === 'signup'

  useEffect(() => {
    api('me').then(setUser).catch(e => {
      if (e.status !== 401) setError('Cannot reach the server. Please refresh.')
    }).finally(() => setBusy(false))
  }, [])

  useEffect(() => {
    if (!signup || !/^[a-z0-9_]{3,30}$/.test(username)) return
    const controller = new AbortController()
    const timer = setTimeout(async () => {
      try {
        const data = await api('available?username=' + encodeURIComponent(username), null, controller.signal)
        if (!controller.signal.aborted) setCheck(data.available)
      } catch { /* The signup endpoint still checks uniqueness. */ }
    }, 300)
    return () => {clearTimeout(timer); controller.abort()}
  }, [signup, username])

  function changeMode(next) {
    setMode(next)
    setMessage('')
    setError('')
    setCheck(null)
  }

  async function submit(event) {
    event.preventDefault()
    const data = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await api(mode, data)
      if (signup) {
        changeMode('signin')
        setMessage('Account created. Sign in with your new password.')
      } else setUser(result)
    } catch (e) {
      setError(e.message)
      if (e.status === 409) setCheck(false)
    } finally { setBusy(false) }
  }

  async function logout() {
    setBusy(true)
    try {
      await api('logout', {})
      setUser(null)
      setUsername('')
      changeMode('signin')
      setMessage('You’re signed out.')
    } catch { setError('Sign-out failed. Please retry.') }
    finally { setBusy(false) }
  }

  return <main>
    <header><span className="logo" aria-hidden="true">•••</span> Relay</header>
    {user ? <section>
      <small>@{user.username}</small>
      <h1>Welcome, {user.name}</h1>
      <div className="empty"><strong>Inbox</strong><p>No messages yet.</p></div>
      <button disabled={busy} onClick={logout}>Sign out</button>
    </section> : <>
      <h1>{signup ? 'Create your account' : 'Welcome back'}</h1>
      <p>{signup ? 'Choose how friends will find you on Relay.' : 'Sign in to open your inbox.'}</p>
      <form key={mode} onSubmit={submit}>
        {signup && <>
          <label>Full name<input required name="name" autoComplete="name" maxLength={80}/></label>
          <div className="row">
            <label>City<input required name="city" autoComplete="address-level2" maxLength={80}/></label>
            <label>Country<input required name="country" autoComplete="country-name" maxLength={80}/></label>
          </div>
        </>}
        <label>Username<input name="username" required autoComplete="username" value={username}
          onChange={e => {setUsername(e.target.value.toLowerCase()); setCheck(null); setError('')}}
          pattern="[a-z0-9_]{3,30}" maxLength={30} title="3–30 letters, digits or underscores"/></label>
        {signup && <small role="status" className={check === false ? 'error' : ''}>
          {check === null ? '3–30 letters, digits or underscores.' : check ? 'Username available' : 'Username taken. Try another one.'}
        </small>}
        <label>Password<input type="password" name="password" required maxLength={128}
          minLength={signup ? 15 : 1} autoComplete={signup ? 'new-password' : 'current-password'}/></label>
        {signup && <small>Use 15–128 characters. A long passphrase works well.</small>}
        <button disabled={busy || (signup && check === false)}>{busy ? 'Please wait…' : signup ? 'Create account' : 'Sign in'}</button>
      </form>
      <button className="link" disabled={busy} onClick={() => changeMode(signup ? 'signin' : 'signup')}>
        {signup ? 'Already registered? Sign in' : 'New to Relay? Create an account'}
      </button>
    </>}
    {message && <p role="status">{message}</p>}
    {error && <p role="alert" className="error">{error}</p>}
  </main>
}
createRoot(document.getElementById('root')).render(<App/>)
