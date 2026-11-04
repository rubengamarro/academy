import { BrowserRouter, Route, Routes } from "react-router";
import { CelebrationProvider } from "./components/Celebrations";
import { ComingSoon } from "./pages/ComingSoon";
import { CourseHome } from "./pages/CourseHome";
import { CourseLayout } from "./pages/CourseLayout";
import { CoursesPage } from "./pages/CoursesPage";
import { ProfilesPage } from "./pages/ProfilesPage";
import { SpeakingChat } from "./pages/speaking/SpeakingChat";
import { SpeakingMenu } from "./pages/speaking/SpeakingMenu";
import { WritingPage } from "./pages/writing/WritingPage";

// Mapa de la web:
//   /                       elegir perfil
//   /p/:profileId           elegir idioma
//   /p/:profileId/:lang     el curso (inicio, speaking, writing, exámenes)
export function App() {
  return (
    <CelebrationProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<ProfilesPage />} />
          <Route path="/p/:profileId" element={<CoursesPage />} />
          <Route path="/p/:profileId/:lang" element={<CourseLayout />}>
            <Route index element={<CourseHome />} />
            <Route path="speaking" element={<SpeakingMenu />} />
            <Route path="speaking/chat/:sessionId" element={<SpeakingChat />} />
            <Route path="writing" element={<WritingPage />} />
            <Route path="practice" element={<ComingSoon title="Exámenes y ejercicios" />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </CelebrationProvider>
  );
}
