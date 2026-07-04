import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import './index.css'
import Layout from './components/Layout/Layout'
import Home from './pages/Home/Home'
import League from './pages/League/League'
import Match from './pages/Match/Match'
import Team from './pages/Team/Team'
import Player from './pages/Player/Player'
import Search from './pages/Search/Search'
import Manager from './pages/Manager/Manager'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Home />} />
          <Route path="/league/:id" element={<League />} />
          <Route path="/match/:id" element={<Match />} />
          <Route path="/team/:id" element={<Team />} />
          <Route path="/player/:id" element={<Player />} />
          <Route path="/manager/:id" element={<Manager />} />
          <Route path="/search" element={<Search />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
