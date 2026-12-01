import { Fragment } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

const PrivateRoute = ({ children }) => {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div style={{ 
        display: 'flex', 
        justifyContent: 'center', 
        alignItems: 'center', 
        height: '100vh' 
      }}>
        <p>Cargando...</p>
      </div>
    );
  }

  if (!user) return <Navigate to="/login" replace />;

  // Si cambia la cuenta (p. ej. desde otra pestaña), la página se monta de nuevo: los formularios
  // iniciados con los datos de la cuenta anterior (como el perfil) no deben guardarse sobre la nueva
  return <Fragment key={user.id}>{children}</Fragment>;
};

export default PrivateRoute;

