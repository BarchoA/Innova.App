import React, { useState, useEffect, useMemo } from 'react';
import axios from 'axios';
import { DragDropContext, Droppable, Draggable } from '@hello-pangea/dnd';
import { 
  Plus, Search, Shield, CreditCard, Banknote, 
  Edit, Trash2, X, Phone, EyeOff, Maximize2, FileText, 
  Lock, HardHat, Eye, Paperclip, Download, UploadCloud
} from 'lucide-react';

import { API_URL } from './constants/config.js';
import { styles } from './styles/componentStyles.js';
import OrderForm from './components/OrderForm.jsx';
import FinanceTable from './components/FinanceTable.jsx';

import './App.css'; 

const KANBAN_COLUMNS = [
  { id: 'APROBACION', label: 'POR APROBAR', color: '#f43f5e', status: 'Aprobación' },
  { id: 'DISENO',     label: 'PRODUCCION',       color: '#38bdf8', status: 'Diseño' },
  { id: 'PROD',       label: 'EMPAQUETADO',   color: '#f59e0b', status: 'En Producción' },
  { id: 'LISTO',      label: 'ENVIADO', color: '#8b5cf6', status: 'Listo para Entrega' },
  { id: 'ENTREGADO',  label: 'ENTREGADO',    color: '#22c55e', status: 'Finalizado' }
];

function App() {
  const [user, setUser] = useState(null);
  const [credentials, setCredentials] = useState({ username: '', password: '' });
  const [tab, setTab] = useState('produccion');
  const [ordenes, setOrdenes] = useState([]);
  const [busqueda, setBusqueda] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [ocultas, setOcultas] = useState([]);
  
  // Estados para archivos
  const [showFilesModal, setShowFilesModal] = useState(false);
  const [selectedOrden, setSelectedOrden] = useState(null);
  const [uploading, setUploading] = useState(false);

  const initialForm = { 
  cliente: "", 
  telefono: "", 
  descripcion: "", 
  total: 0, 
  abono_efectivo: 0, 
  abono_transferencia: 0, 
  es_online: false,
  servicio: "GENERAL", // Asegúrate de que no esté vacío
  necesita_envio: false, 
  ciudad: "QUITO"      // Pon un valor por defecto
};
  const [form, setForm] = useState(initialForm);

  const handleLogin = async (e) => {
    e.preventDefault();
    try {
      const res = await axios.post(`${API_URL}/login`, credentials);
      setUser({ role: res.data.role });
      setTab(res.data.role === 'admin' ? 'finanzas' : 'produccion');
    } catch (e) { alert("Credenciales incorrectas."); }
  };

  const cargarDatos = async () => {
    try {
      const res = await axios.get(`${API_URL}/ordenes`);
      setOrdenes(res.data);
    } catch (e) { console.error("Error al cargar datos", e); }
  };

  useEffect(() => { if (user) cargarDatos(); }, [user]);

  // --- GESTIÓN DE ARCHIVOS ---
  const handleUploadFiles = async (tipo, files) => {
    if (!files.length) return;
    setUploading(true);
    const data = new FormData();
    data.append("tipo", tipo);
    Array.from(files).forEach(f => data.append("files", f));

    try {
      await axios.post(`${API_URL}/ordenes/${selectedOrden.id}/upload`, data);
      const res = await axios.get(`${API_URL}/ordenes`);
      const ordenActualizada = res.data.find(o => o.id === selectedOrden.id);
      setSelectedOrden(ordenActualizada);
      setOrdenes(res.data);
    } catch (e) { alert("Error al subir."); }
    finally { setUploading(false); }
  };

  const handleDeleteFile = async (fileId) => {
    if (!window.confirm("¿Eliminar este archivo permanentemente?")) return;
    try {
      await axios.delete(`${API_URL}/archivos/${fileId}`);
      const res = await axios.get(`${API_URL}/ordenes`);
      setSelectedOrden(res.data.find(o => o.id === selectedOrden.id));
      setOrdenes(res.data);
    } catch (e) { alert("No se pudo eliminar."); }
  };

  const onDragEnd = async (result) => {
  if (user?.role === 'lector') return;
  const { destination, source, draggableId } = result;
  if (!destination || (destination.droppableId === source.droppableId && destination.index === source.index)) return;

  const nuevaCol = KANBAN_COLUMNS.find(c => c.id === destination.droppableId);
  const nuevoEstado = nuevaCol.status;

  // Actualización visual inmediata
  const nuevasOrdenes = Array.from(ordenes);
  // Convertimos draggableId a número para encontrar la orden
  const ordenIndex = nuevasOrdenes.findIndex(o => String(o.id) === String(draggableId));
  
  if (ordenIndex !== -1) {
    nuevasOrdenes[ordenIndex].estado = nuevoEstado;
    setOrdenes(nuevasOrdenes);
  }

  try {
    // Enviamos el ID tal cual a la API
    await axios.put(`${API_URL}/ordenes/${draggableId}/update_status`, { nuevo_estado: nuevoEstado });
  } catch (e) {
    console.error("Error al mover:", e);
    cargarDatos(); // Revertir si falla
  }
};

  const handleDescargarPDF = async (id, numero_orden) => {
    if (!id) {
        alert("Error: No se encontró el ID de la orden.");
        return;
    }

    try {
      // Usamos la URL completa para evitar errores de ruta relativa
      const res = await axios.get(`${API_URL}/ordenes/${id}/pdf`, { 
          responseType: 'blob',
          headers: { 'Accept': 'application/pdf' }
      });

      const blob = new Blob([res.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      
      const link = document.createElement('a');
      link.href = url;
      link.download = `Orden_${numero_orden || 'S_N'}.pdf`;
      document.body.appendChild(link);
      link.click();
      
      // Limpieza
      setTimeout(() => {
          window.URL.revokeObjectURL(url);
          link.remove();
      }, 100);

    } catch (e) { 
      console.error("Error al descargar PDF:", e);
      alert("Error al generar el PDF. Revisa la terminal del servidor."); 
    }
  };
  const handlePagarRapido = async (id, metodo) => {
    // Verificamos que el ID exista
    if (!id) return;
    
    try {
      // Enviamos el método en el cuerpo (body)
      await axios.put(`${API_URL}/ordenes/${id}/pagar_saldo`, { metodo: metodo });
      
      // Recargamos los datos para ver el cambio de color de la tarjeta
      await cargarDatos();
    } catch (e) { 
      console.error("Error en pago:", e);
      alert("No se pudo registrar el pago."); 
    }
};

const handleEliminar = async (id) => {
    if (!id) return;
    
    if (window.confirm("¿Seguro que deseas ELIMINAR esta orden? No se puede deshacer.")) {
      try {
        await axios.delete(`${API_URL}/ordenes/${id}`);
        await cargarDatos();
      } catch (e) {
        console.error("Error al eliminar:", e);
        alert("Error al eliminar la orden de la base de datos.");
      }
    }
};
  const handleGuardar = async (datosForm) => {
  // 1. Limpieza de datos (Aseguramos que los números sean números y no strings)
  const payload = {
    ...datosForm,
    total: Number(datosForm.total) || 0,
    abono_efectivo: Number(datosForm.abono_efectivo) || 0,
    abono_transferencia: Number(datosForm.abono_transferencia) || 0,
    // Aseguramos valores por defecto para que FastAPI no dé error 400
    servicio: datosForm.servicio || "General",
    ciudad: datosForm.ciudad || "Quito",
    telefono: datosForm.telefono || "0900000000"
  };

  try {
    if (payload.id) {
      // Editar orden existente
      await axios.put(`${API_URL}/ordenes/${payload.id}/update_data`, payload);
    } else {
      // Crear nueva orden
      const res = await axios.post(`${API_URL}/ordenes`, payload);
      
      // Si el backend responde con la nueva orden, preguntamos por el PDF
      if (res.data && res.data.id) {
        if (window.confirm("✅ Orden guardada. ¿Deseas descargar el comprobante PDF?")) {
          handleDescargarPDF(res.data.id, res.data.numero_orden);
        }
      }
    }
    
    // Refrescar la lista y cerrar modal
    await cargarDatos();
    setShowForm(false);
    
  } catch (e) {
    console.error("Error detallado:", e.response?.data);
    alert(`Error al guardar: ${e.response?.data?.detail || "Revisa la consola"}`);
  }
};

  const toggleOcultar = (id) => setOcultas(p => p.includes(id) ? p.filter(i => i !== id) : [...p, id]);
  const abrirEditar = (orden) => { setForm({ ...initialForm, ...orden }); setShowForm(true); };

  const filtradas = useMemo(() => {
    return ordenes.filter(o => {
      const b = busqueda.toLowerCase();
      const match = (o.cliente || "").toLowerCase().includes(b) || String(o.numero_orden).includes(b) || (o.descripcion || "").toLowerCase().includes(b);
      if (tab === 'finanzas') return match;
      return match && (tab === 'online' ? o.es_online : !o.es_online);
    });
  }, [ordenes, busqueda, tab]);

  if (!user) {
    return (
      <div style={{ display: 'flex', height: '100vh', justifyContent: 'center', alignItems: 'center', backgroundColor: '#0f172a' }}>
        <form onSubmit={handleLogin} style={{ backgroundColor: '#1e293b', padding: '40px', borderRadius: '12px', width: '350px', display: 'flex', flexDirection: 'column', gap: '20px', border: '1px solid #334155' }}>
          <h2 style={{ color: 'white', textAlign: 'center' }}>Innova<span style={{color:'#38bdf8'}}>Pixel</span></h2>
          <div style={{ display: 'flex', alignItems: 'center', backgroundColor: '#0f172a', padding: '10px 15px', borderRadius: '8px' }}>
            <Lock size={18} color="#94a3b8" />
            <input required type="text" placeholder="Usuario" style={{ background: 'transparent', border: 'none', color: 'white', marginLeft: '10px', outline: 'none', width: '100%' }} onChange={e => setCredentials({...credentials, username: e.target.value})} />
          </div>
          <div style={{ display: 'flex', alignItems: 'center', backgroundColor: '#0f172a', padding: '10px 15px', borderRadius: '8px' }}>
            <Lock size={18} color="#94a3b8" />
            <input required type="password" placeholder="Contraseña" style={{ background: 'transparent', border: 'none', color: 'white', marginLeft: '10px', outline: 'none', width: '100%' }} onChange={e => setCredentials({...credentials, password: e.target.value})} />
          </div>
          <button type="submit" style={{ backgroundColor: '#38bdf8', color: 'white', border: 'none', padding: '12px', borderRadius: '8px', fontWeight: 'bold', cursor: 'pointer' }}>INICIAR SESIÓN</button>
        </form>
      </div>
    );
  }

  return (
    <div className="app-shell">
      {showForm && user.role === 'admin' && (
        <div className="form-overlay">
          <div className="form-modal-content">
            <div className="form-modal-header">
              <h3>{form.id ? 'MODIFICAR' : 'NUEVA'} ORDEN</h3>
              <button onClick={() => setShowForm(false)}><X size={20}/></button>
            </div>
            <OrderForm form={form} setForm={setForm} handleGuardar={handleGuardar} />
          </div>
        </div>
      )}

      {showFilesModal && selectedOrden && (
        <div className="form-overlay">
          <div className="form-modal-content files-modal">
            <div className="form-modal-header">
              <h3>Archivos #{selectedOrden.numero_orden}</h3>
              <button onClick={() => setShowFilesModal(false)}><X size={20}/></button>
            </div>
            <div className="files-grid" style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '15px', padding: '20px' }}>
              {['DISEÑO', 'PDF', 'GUIA'].map(tipo => (
                <div key={tipo} className="file-section" style={{ backgroundColor: '#0f172a', padding: '15px', borderRadius: '8px' }}>
                  <h4 style={{ color: 'white', marginBottom: '10px', fontSize: '13px', borderBottom: '1px solid #334155', paddingBottom: '5px' }}>{tipo}</h4>
                  
                  {user.role === 'admin' && (
                    <label className="upload-label" style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#38bdf8', cursor: 'pointer', fontSize: '12px', marginBottom: '10px' }}>
                      <UploadCloud size={16}/> Subir
                      <input type="file" multiple hidden onChange={(e) => handleUploadFiles(tipo, e.target.files)} />
                    </label>
                  )}

                  <div className="files-list">
                    {selectedOrden.archivos?.filter(a => a.tipo === tipo).map(file => (
                      <div key={file.id} style={{ display: 'flex', justifyContent: 'space-between', color: '#94a3b8', fontSize: '11px', marginBottom: '5px', background: '#1e293b', padding: '5px', borderRadius: '4px', alignItems: 'center' }}>
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', width: '65%' }} title={file.nombre}>{file.nombre}</span>
                        <div style={{ display:'flex', gap:'5px' }}>
                          <a href={`${file.url}`} target="_blank" rel="noreferrer" style={{ color: '#38bdf8' }}><Download size={14}/></a>
                          {user.role === 'admin' && (
                            <button onClick={() => handleDeleteFile(file.id)} style={{ background:'transparent', border:'none', color:'#ef4444', cursor:'pointer', padding:0 }}><Trash2 size={14}/></button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            {uploading && <p style={{ color: '#38bdf8', textAlign: 'center', paddingBottom: '10px', fontSize:'12px' }}>Procesando...</p>}
          </div>
        </div>
      )}

      <nav style={{ ...styles.navbar, display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '10px 25px', background: 'white', borderBottom: '1px solid #e2e8f0' }}>
        <div style={{display:'flex', alignItems:'center', gap:'20px'}}>
          <div style={{...styles.logo, fontSize: '22px', fontWeight: 'bold'}}>
            Innova<span style={{color:'#38bdf8'}}>Pixel</span>
          </div>
          {user.role === 'admin' && (
            <button style={{ ...styles.menuActive, display: 'flex', alignItems: 'center', gap: '8px', background: '#22c55e', padding: '8px 16px', borderRadius: '8px', color: 'white', border: 'none', fontWeight: 'bold', cursor: 'pointer' }} 
              onClick={() => { setForm(initialForm); setShowForm(true); }}>
              <Plus size={18}/> NUEVA ORDEN
            </button>
          )}
        </div>

        <div style={{display:'flex', alignItems:'center', gap:'20px'}}>
          <div style={{...styles.searchBox, display: 'flex', alignItems: 'center', background: '#f8fafc', padding: '6px 12px', borderRadius: '8px', border: '1px solid #e2e8f0'}}>
            <Search size={16} color="#94a3b8" />
            <input style={{...styles.searchInput, border: 'none', background: 'transparent', marginLeft: '8px', outline: 'none', width: '200px'}} 
              placeholder="Buscar cliente o #..." value={busqueda} onChange={(e) => setBusqueda(e.target.value)} />
          </div>

          <div style={{ display: 'flex', background: '#f1f5f9', padding: '4px', borderRadius: '10px', gap: '4px' }}>
            <button onClick={() => setTab('produccion')} style={{ padding: '8px 20px', borderRadius: '8px', border: 'none', fontSize: '13px', fontWeight: 'bold', cursor: 'pointer', transition: 'all 0.2s', background: tab === 'produccion' ? '#38bdf8' : 'transparent', color: tab === 'produccion' ? 'white' : '#64748b' }}>
              ORDENES
            </button>
            {user.role === 'admin' && (
              <button onClick={() => setTab('finanzas')} style={{ padding: '8px 20px', borderRadius: '8px', border: 'none', fontSize: '13px', fontWeight: 'bold', cursor: 'pointer', transition: 'all 0.2s', background: tab === 'finanzas' ? '#38bdf8' : 'transparent', color: tab === 'finanzas' ? 'white' : '#64748b' }}>
                FINANZAS
              </button>
            )}
          </div>
        </div>

        <div style={{display:'flex', alignItems:'center', gap:'12px'}}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', padding: '6px 12px', borderRadius: '8px', border: '2px solid', borderColor: user.role === 'admin' ? '#ef4444' : '#22c55e', background: 'white', color: '#000000', fontWeight: '900', fontSize: '12px', cursor: 'default' }}>
             {user.role === 'admin' ? <Shield size={14} color="#ef4444"/> : <HardHat size={14} color="#22c55e"/>} 
             {user.role.toUpperCase()}
          </div>
          <button style={{ padding: '6px 12px', borderRadius: '8px', border: '1px solid #cbd5e1', background: 'white', color: '#64748b', fontSize: '12px', fontWeight: 'bold', cursor: 'pointer' }} onClick={() => setUser(null)}>
            SALIR
          </button>
        </div>
      </nav>

      <div className="workspace">
        {tab === 'finanzas' && user.role === 'admin' ? (
          <div style={{padding: '20px', width: '100%'}}><FinanceTable ordenes={filtradas} /></div>
        ) : (
          <DragDropContext onDragEnd={onDragEnd}>
            <div className="kanban-grid-modern">
              {KANBAN_COLUMNS.filter(col => user.role === 'admin' || col.status !== 'Aprobación').map(col => {
                const ordenesCol = filtradas.filter(o => o.estado === col.status);
                const visibles = ordenesCol.filter(o => !ocultas.includes(o.id));
                const listOcultas = ordenesCol.filter(o => ocultas.includes(o.id));

                return (
                  <Droppable droppableId={col.id} key={col.id}>
                    {(provided, snapshot) => (
                      <div {...provided.droppableProps} ref={provided.innerRef} className={`kanban-col ${snapshot.isDraggingOver ? 'dragging-over' : ''}`}>
                        <div className="col-header" style={{ borderBottom: `3px solid ${col.color}` }}>
                          <h3>{col.label}</h3>
                          <span className="count">{ordenesCol.length}</span>
                        </div>

                        {listOcultas.length > 0 && (
                          <div className="hidden-row">
                            {listOcultas.map(o => (
                              <div key={o.id} className="mini-badge-large" onClick={() => toggleOcultar(o.id)}><Maximize2 size={12}/> <strong>#{o.numero_orden}</strong></div>
                            ))}
                          </div>
                        )}

                        <div className="col-content-scroll">
                          {visibles.map((o, index) => (
                            <Draggable key={o.id} draggableId={String(o.id)} index={index} isDragDisabled={user.role === 'lector'}>
                              {(provided, snapshot) => (
                                <div ref={provided.innerRef} {...provided.draggableProps} {...provided.dragHandleProps} className={`card-mini-horizontal ${snapshot.isDragging ? 'dragging' : ''}`}>
                                  <div className="card-header-top">
                                    <span style={{ color: col.color, fontWeight:'900', fontSize:'13px' }}>#{o.numero_orden}</span>
                                    <div className="action-group">
                                      <button onClick={() => {setSelectedOrden(o); setShowFilesModal(true);}} title="Archivos" style={{background:'transparent', border:'none', cursor:'pointer'}}>
                                        <Paperclip size={15} color={o.archivos?.length > 0 ? '#38bdf8' : '#94a3b8'}/>
                                      </button>
                                      <button onClick={() => toggleOcultar(o.id)} style={{background:'transparent', border:'none', cursor:'pointer', color:'#94a3b8'}}><EyeOff size={15}/></button>
                                      <a href={`https://wa.me/593${o.telefono.replace(/\D/g, '').replace(/^0/, '')}`} target="_blank" rel="noreferrer" className="ws-btn" style={{color:'#22c55e', textDecoration:'none', fontWeight:'bold', fontSize:'12px'}}>WS</a>
                                    </div>
                                  </div>
                                  
                                  <div className="card-body-compact" onClick={() => user.role === 'admin' && abrirEditar(o)} style={{cursor: user.role === 'admin' ? 'pointer' : 'default'}}>
                                    <p className="desc-truncated">{o.descripcion}</p>
                                    <h4 className="client-name">{o.cliente}</h4>
                                    <div className={`fin-row ${o.saldo_pendiente > 0 ? 'debt' : 'paid'}`}>
                                      <span className="label">SALDO</span>
                                      <span className="val">${o.saldo_pendiente.toFixed(2)}</span>
                                    </div>
                                  </div>

                                  <div className="card-footer-actions">
                                    <button onClick={() => handleDescargarPDF(o.id, o.numero_orden)} style={{...styles.btnPay, color:'#a855f7'}} title="PDF Orden"><FileText size={14}/></button>
                                    {user.role === 'admin' && (
                                      <>
                                        <button onClick={() => handlePagarRapido(o.id, 'efectivo')} disabled={o.saldo_pendiente <= 0} style={styles.btnPay} title="Pagar Efectivo"><Banknote size={14}/> Efe</button>
                                        <button onClick={() => handlePagarRapido(o.id, 'transferencia')} disabled={o.saldo_pendiente <= 0} style={styles.btnPay} title="Pagar Transferencia"><CreditCard size={14}/> Tra</button>
                                        <button onClick={() => handleEliminar(o.id)} style={{...styles.btnPay, color:'#ef4444'}} title="Eliminar"><Trash2 size={14}/></button>
                                      </>
                                    )}
                                  </div>
                                </div>
                              )}
                            </Draggable>
                          ))}
                          {provided.placeholder}
                        </div>
                      </div>
                    )}
                  </Droppable>
                );
              })}
            </div>
          </DragDropContext>
        )}
      </div>
    </div>
  );
}

export default App;