import { Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import CreateLesson from './pages/CreateLesson'
import LessonLibrary from './pages/LessonLibrary'
import LessonDetails from './pages/LessonDetails'

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/create" element={<CreateLesson />} />
        <Route path="/library" element={<LessonLibrary />} />
        <Route path="/lessons/:id" element={<LessonDetails />} />
      </Route>
    </Routes>
  )
}
