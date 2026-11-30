import { useState, useEffect, useCallback } from "react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";
import { fetchAllClients } from "../../services/clientsService";
import { fetchAllPages } from "../../services/fetchAllPages";
import { apiErrorMessage, formatDate } from "../../utils/format";
import { 
  Plus, 
  FolderKanban, 
  Users, 
  Calendar, 
  Edit2, 
  Trash2,
  Eye,
  AlertCircle,
  CheckCircle,
  Loader
} from "lucide-react";
import ProyectoVer from "./ProyectoVer";
import ProyectoDetalle from "./ProyectoDetalle";
import "./Proyectos.css";

function Proyectos() {
  const { user } = useAuth();
  const [proyectos, setProyectos] = useState([]);
  const [proyectosComoColaborador, setProyectosComoColaborador] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [formData, setFormData] = useState({ name: "", description: "", client_id: "" });
  const [misClientes, setMisClientes] = useState([]);
  const [submitting, setSubmitting] = useState(false);
  // Errores del formulario "Nuevo Proyecto": van dentro del modal. En el aviso de la página
  // quedaban detrás del fondo del modal y parecía que "Crear Proyecto" no hacía nada
  const [formError, setFormError] = useState("");
  const [selectedProyecto, setSelectedProyecto] = useState(null);
  const [modoEdicion, setModoEdicion] = useState(false);

  const fetchProyectos = useCallback(async () => {
    if (!user?.id) {
      console.error("Usuario no disponible");
      return;
    }
    
    try {
      // El spinner de pantalla completa solo se muestra en la carga inicial
      setError("");
      
      // Proyectos creados por mí, todas las páginas: con una sola petición de 100, los proyectos
      // propios que no cabían (la API también lista aquellos en los que colaboro) desaparecían
      const allProjects = await fetchAllPages("/api/projects/", {
        order_by: "updated_at",
        order_dir: "desc",
        creator_id: user.id
      });
      
      // FILTRAR: Solo mostrar proyectos donde soy el creador (id_user === user.id)
      const myProjects = allProjects.filter(p => p.id_user === user.id);
      
      // Proyectos donde soy colaborador (se calcularán después de cargar project_members)
      setProyectos(myProjects);
    } catch (err) {
      console.error("Error al cargar proyectos:", err);
      setError("Error al cargar los proyectos. Intenta de nuevo.");
    } finally {
      setLoading(false);
    }
  }, [user?.id]);

  const fetchProjectMembers = useCallback(async () => {
    try {
      // Obtener todos los project members para el usuario actual
      const response = await api.get(`/api/project-members/user/${user?.id}`);
      const members = response.data || [];
      
      // Obtener los proyectos donde soy colaborador (no creador)
      const collaboratorProjectIds = members.map(member => member.project_id);
      
      // Obtener detalles de esos proyectos
      const collaboratorProjects = [];
      for (const projectId of collaboratorProjectIds) {
        try {
          const projectResponse = await api.get(`/api/projects/${projectId}`);
          collaboratorProjects.push(projectResponse.data);
        } catch (err) {
          console.error(`Error al cargar proyecto ${projectId}:`, err);
        }
      }
      
      setProyectosComoColaborador(collaboratorProjects);
    } catch (err) {
      console.error("Error al cargar project members:", err);
      setProyectosComoColaborador([]);
    }
  }, [user?.id]);

  // Cargar proyectos del usuario
  useEffect(() => {
    if (user?.id) {
      fetchProyectos();
      fetchProjectMembers();
    }
  }, [user?.id, fetchProyectos, fetchProjectMembers]);

  const handleOpenModal = () => {
    setFormError("");
    setShowModal(true);
    setFormData({ name: "", description: "", client_id: "" });
    // Clientes para el selector (opcional)
    fetchAllClients().then(setMisClientes).catch(() => setMisClientes([]));
  };

  const handleCloseModal = () => {
    if (submitting) return;
    setShowModal(false);
    setFormError("");
    setFormData({ name: "", description: "", client_id: "" });
  };

  const handleChange = (e) => {
    const { name, value } = e.target;
    setFormData(prev => ({
      ...prev,
      [name]: value
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    
    if (!formData.name.trim()) {
      setFormError("El nombre del proyecto es obligatorio");
      return;
    }

    try {
      setSubmitting(true);
      setFormError("");
      
      await api.post("/api/projects/", {
        name: formData.name,
        description: formData.description,
        client_id: formData.client_id ? Number(formData.client_id) : null
      });
      
      // Cerrar modal
      setShowModal(false);
      setFormData({ name: "", description: "", client_id: "" });

      // Refrescar la lista de proyectos
      await fetchProyectos();
      
    } catch (err) {
      console.error("Error al crear proyecto:", err);
      // detail es una lista en un 422: renderizarla tal cual rompía la página
      setFormError(apiErrorMessage(err, "Error al crear el proyecto"));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (projectId) => {
    if (!window.confirm("¿Estás seguro de eliminar este proyecto?")) {
      return;
    }

    try {
      await api.delete(`/api/projects/${projectId}`);
      // Refrescar la lista de proyectos
      await fetchProyectos();
      await fetchProjectMembers();
    } catch (err) {
      console.error("Error al eliminar proyecto:", err);
      alert("Error al eliminar el proyecto");
    }
  };

  // Combinar proyectos creados y como colaborador para mostrar en la tabla
  const todosLosProyectos = [...proyectos, ...proyectosComoColaborador];

  if (loading) {
    return (
      <div className="proyectos-container">
        <div className="loading-state">
          <Loader size={48} className="spinner" />
          <p>Cargando proyectos...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="proyectos-container">
      {/* Header */}
      <div className="proyectos-header">
        <div className="header-title">
          <FolderKanban size={32} />
          <div>
            <h1>Mis Proyectos</h1>
            <p>Gestiona tus proyectos y colaboraciones</p>
          </div>
        </div>
        <button className="btn-primary" onClick={handleOpenModal}>
          <Plus size={20} />
          Nuevo Proyecto
        </button>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="alert alert-danger alert-dismissible fade show" role="alert">
          <AlertCircle size={20} />
          <span>{error}</span>
          <button 
            type="button" 
            className="btn-close" 
            onClick={() => setError("")}
            aria-label="Close"
          ></button>
        </div>
      )}

      {/* Stats Cards */}
      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-icon proyectos-icon">
            <FolderKanban size={24} />
          </div>
          <div className="stat-info">
            <h3>{proyectos.length + proyectosComoColaborador.length}</h3>
            <p>Total Proyectos</p>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon creados-icon">
            <CheckCircle size={24} />
          </div>
          <div className="stat-info">
            <h3>{proyectos.filter(p => p.id_user === user?.id).length}</h3>
            <p>Creados por mí</p>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-icon colaborador-icon">
            <Users size={24} />
          </div>
          <div className="stat-info">
            <h3>{proyectosComoColaborador.length}</h3>
            <p>Como colaborador</p>
          </div>
        </div>
      </div>

      {/* Tabla de Proyectos */}
      <div className="proyectos-table-container">
        {todosLosProyectos.length === 0 ? (
          <div className="empty-state">
            <FolderKanban size={64} />
            <h3>No tienes proyectos</h3>
            <p>Crea tu primer proyecto para comenzar</p>
            <button className="btn-primary" onClick={handleOpenModal}>
              <Plus size={20} />
              Crear Proyecto
            </button>
          </div>
        ) : (
          <div className="table-responsive">
            <table className="table table-hover">
              <thead>
                <tr>
                  <th>Proyecto</th>
                  <th>Cliente</th>
                  <th>Descripción</th>
                  <th>Creador</th>
                  <th>Actualizado</th>
                  <th className="text-center">Acciones</th>
                </tr>
              </thead>
              <tbody>
                {todosLosProyectos.map((proyecto) => (
                  <tr key={proyecto.id}>
                    <td>
                      <div className="proyecto-name">
                        <FolderKanban size={18} />
                        <strong>{proyecto.name}</strong>
                        {proyecto.id_user === user?.id ? (
                          <span className="badge-owner">Propietario</span>
                        ) : (
                          <span className="badge-collaborator">Colaborador</span>
                        )}
                      </div>
                    </td>
                    <td>
                      {proyecto.client_name ? (
                        <span className="client-chip">{proyecto.client_name}</span>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                    <td>
                      <span className="text-muted">
                        {proyecto.description || "Sin descripción"}
                      </span>
                    </td>
                    <td>
                      <span className="creator-email">
                        {proyecto.creator_email || "Desconocido"}
                      </span>
                    </td>
                    <td>
                      <span className="date-text">
                        <Calendar size={14} />
                        {formatDate(proyecto.updated_at, "N/A")}
                      </span>
                    </td>
                    <td>
                      <div className="actions-buttons">
                        <button 
                          className="btn-action btn-view" 
                          title="Ver detalles"
                          onClick={() => {
                            setSelectedProyecto(proyecto);
                            setModoEdicion(false);
                          }}
                        >
                          <Eye size={18} />
                        </button>
                        {/* Botón de editar/gestionar - Owner o Colaborador */}
                        <button 
                          className="btn-action btn-edit" 
                          title={proyecto.id_user === user?.id ? "Editar" : "Gestionar mis tareas"}
                          onClick={() => {
                            setSelectedProyecto(proyecto);
                            setModoEdicion(true);
                          }}
                        >
                          <Edit2 size={18} />
                        </button>
                        {/* Solo el owner puede eliminar */}
                        {proyecto.id_user === user?.id && (
                          <button 
                            className="btn-action btn-delete" 
                            title="Eliminar"
                            onClick={() => handleDelete(proyecto.id)}
                          >
                            <Trash2 size={18} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Modal de Nuevo Proyecto */}
      {showModal && (
        <>
          <div className="modal-backdrop fade show" onClick={handleCloseModal}></div>
          <div className="modal fade show d-block" tabIndex="-1">
            <div className="modal-dialog modal-dialog-centered">
              <div className="modal-content">
                <div className="modal-header">
                  <h5 className="modal-title">
                    <FolderKanban size={24} />
                    Nuevo Proyecto
                  </h5>
                  <button 
                    type="button" 
                    className="btn-close" 
                    onClick={handleCloseModal}
                    aria-label="Close"
                  ></button>
                </div>
                <form onSubmit={handleSubmit}>
                  <div className="modal-body">
                    {formError && (
                      <div className="alert alert-danger" role="alert">
                        <AlertCircle size={18} />
                        <span>{formError}</span>
                      </div>
                    )}
                    <div className="mb-3">
                      <label htmlFor="name" className="form-label">
                        Nombre del Proyecto <span className="text-danger">*</span>
                      </label>
                      <input
                        type="text"
                        className="form-control"
                        id="name"
                        name="name"
                        value={formData.name}
                        onChange={handleChange}
                        placeholder="Ej: Sistema de Gestión"
                        required
                        maxLength={100}
                      />
                    </div>
                    <div className="mb-3">
                      <label htmlFor="description" className="form-label">
                        Descripción
                      </label>
                      <textarea
                        className="form-control"
                        id="description"
                        name="description"
                        value={formData.description}
                        onChange={handleChange}
                        placeholder="Describe brevemente el proyecto"
                        rows={3}
                        maxLength={150}
                      ></textarea>
                      <small className="form-text text-muted">
                        Máximo 150 caracteres
                      </small>
                    </div>
                    <div className="mb-3">
                      <label htmlFor="client_id" className="form-label">
                        Cliente
                      </label>
                      <select
                        className="form-select"
                        id="client_id"
                        name="client_id"
                        value={formData.client_id}
                        onChange={handleChange}
                      >
                        <option value="">Sin cliente</option>
                        {misClientes.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.name}{c.company ? ` · ${c.company}` : ""}
                          </option>
                        ))}
                      </select>
                      <small className="form-text text-muted">
                        Opcional. Para quién es el proyecto.
                      </small>
                    </div>
                  </div>
                  <div className="modal-footer">
                    <button 
                      type="button" 
                      className="btn btn-secondary" 
                      onClick={handleCloseModal}
                      disabled={submitting}
                    >
                      Cancelar
                    </button>
                    <button 
                      type="submit" 
                      className="btn btn-primary"
                      disabled={submitting}
                    >
                      {submitting ? (
                        <>
                          <Loader size={18} className="spinner" />
                          Creando...
                        </>
                      ) : (
                        <>
                          <CheckCircle size={18} />
                          Crear Proyecto
                        </>
                      )}
                    </button>
                  </div>
                </form>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Modales de Proyecto */}
      {selectedProyecto && !modoEdicion && (
        <ProyectoVer
          proyecto={selectedProyecto}
          onClose={() => {
            setSelectedProyecto(null);
            setModoEdicion(false);
          }}
        />
      )}

      {selectedProyecto && modoEdicion && (
        <ProyectoDetalle
          proyecto={selectedProyecto}
          onClose={() => {
            setSelectedProyecto(null);
            setModoEdicion(false);
          }}
          onUpdate={(updated) => {
            setSelectedProyecto(updated);
            fetchProyectos();
          }}
        />
      )}
    </div>
  );
}

export default Proyectos;
