import { RouterProvider } from "react-router-dom";
import RouteLoaderScreen from "./components/layout/RouteLoaderScreen";
import { router } from "./app/router";
import { getRandomLoadingMessage } from "./lib/loadingMessages";
import { LanguageProvider } from "./context/LanguageContext";
import InitialLanguagePromptModal from "./components/layout/InitialLanguagePromptModal";

function App() {
  return (
    <LanguageProvider>
      <InitialLanguagePromptModal />
      <RouterProvider
        fallbackElement={<RouteLoaderScreen message={getRandomLoadingMessage()} />}
        router={router}
      />
    </LanguageProvider>
  );
}

export default App;
