import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AnomaliasPage } from "./pages/AnomaliasPage";
import { CalidadPage } from "./pages/CalidadPage";
import { ContratacionesPage } from "./pages/ContratacionesPage";
import { EntidadesPage } from "./pages/EntidadesPage";
import { GeografiaPage } from "./pages/GeografiaPage";
import { OverviewPage } from "./pages/OverviewPage";
import { PipelinePage } from "./pages/PipelinePage";
import { ProveedoresPage } from "./pages/ProveedoresPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      retry: 1,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/proveedores" element={<ProveedoresPage />} />
            <Route path="/entidades" element={<EntidadesPage />} />
            <Route path="/contrataciones" element={<ContratacionesPage />} />
            <Route path="/geografia" element={<GeografiaPage />} />
            <Route path="/anomalias" element={<AnomaliasPage />} />
            <Route path="/pipeline" element={<PipelinePage />} />
            <Route path="/calidad" element={<CalidadPage />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
