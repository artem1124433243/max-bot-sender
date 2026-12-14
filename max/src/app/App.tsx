import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from '@/shared/auth/AuthProvider';
import { AppRoutes } from './router/AppRoutes';

export default function App() {
  return (
    <BrowserRouter basename={import.meta.env.BASE_URL}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
