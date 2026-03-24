from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Response, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, Boolean, func, ForeignKey
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from datetime import datetime
from pydantic import BaseModel
from typing import List, Optional
import os
import shutil
from fpdf import FPDF
import io

# --- CONFIGURACIÓN DE BASE DE DATOS ---
SQLALCHEMY_DATABASE_URL = "sqlite:///./pixel.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# --- CONFIGURACIÓN DE ARCHIVOS ---
UPLOAD_DIR = "uploads"
if not os.path.exists(UPLOAD_DIR):
    os.makedirs(UPLOAD_DIR)

USER_DB = {
    "admin": "admin123",
    "prod": "prod123",
    "lector": "read123"
}

# --- MODELOS (Base de Datos) ---

class Archivo(Base):
    __tablename__ = "archivos"
    id = Column(Integer, primary_key=True, index=True)
    orden_id = Column(Integer, ForeignKey("ordenes.id", ondelete="CASCADE"))
    nombre_original = Column(String)
    nombre_servidor = Column(String)  # Nombre físico único en el disco
    tipo_categoria = Column(String)   # 'DISEÑO', 'PDF', 'GUIA'
    fecha_subida = Column(DateTime, default=datetime.now)
    
    orden = relationship("Orden", back_populates="adjuntos")

class Orden(Base):
    __tablename__ = "ordenes"
    id = Column(Integer, primary_key=True, index=True)
    numero_orden = Column(Integer, unique=True)
    cliente = Column(String)
    telefono = Column(String)
    descripcion = Column(Text)
    estado = Column(String, default="Aprobación")
    total = Column(Float, default=0.0)
    abono_efectivo = Column(Float, default=0.0)
    abono_transferencia = Column(Float, default=0.0)
    saldo_pendiente = Column(Float, default=0.0)
    fecha = Column(DateTime, default=datetime.now)
    fecha_entrega = Column(String, nullable=True)
    notas = Column(Text, default="")
    es_online = Column(Boolean, default=False)
    necesita_envio = Column(Boolean, default=False)
    ciudad = Column(String, default="")
    servicio = Column(String, default="")
    
    adjuntos = relationship("Archivo", back_populates="orden", cascade="all, delete-orphan")

class RedesImport(Base):
    __tablename__ = "redes_historial"
    id = Column(Integer, primary_key=True, index=True)
    presupuesto_id = Column(String)
    cliente = Column(String)
    total = Column(Float)
    fecha_importacion = Column(DateTime, default=datetime.now)

Base.metadata.create_all(bind=engine)

# --- APP Y MIDDLEWARE ---
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# --- SCHEMAS (Pydantic) ---
class LoginRequest(BaseModel):
    username: str
    password: str

class PagoUpdate(BaseModel): 
    metodo: str

class EstadoUpdate(BaseModel):
    nuevo_estado: str

class OrdenUpdate(BaseModel):
    cliente: str
    telefono: str
    descripcion: str
    total: float
    abono_efectivo: float
    abono_transferencia: float
    servicio: Optional[str] = ""
    necesita_envio: Optional[bool] = False
    ciudad: Optional[str] = ""

class BulkRedes(BaseModel):
    ordenes: List[dict]

# --- DEPENDENCIA DB ---
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# --- ENDPOINTS ---

@app.post("/login")
def login(data: LoginRequest):
    if data.username in USER_DB and USER_DB[data.username] == data.password:
        return {"role": data.username}
    raise HTTPException(status_code=401, detail="Credenciales incorrectas")

@app.get("/ordenes")
def listar_ordenes(db: Session = Depends(get_db)):
    ordenes = db.query(Orden).order_by(Orden.id.desc()).all()
    res = []
    for o in ordenes:
        adjuntos_list = [{
            "id": a.id,
            "nombre": a.nombre_original,
            "url": f"/uploads/{a.nombre_servidor}",
            "tipo": a.tipo_categoria
        } for a in o.adjuntos]

        res.append({
            "id": o.id,
            "numero_orden": o.numero_orden,
            "cliente": o.cliente,
            "telefono": o.telefono,
            "descripcion": o.descripcion,
            "estado": o.estado,
            "total": o.total,
            "abono_efectivo": o.abono_efectivo,
            "abono_transferencia": o.abono_transferencia,
            "saldo_pendiente": o.saldo_pendiente,
            "fecha": o.fecha.isoformat() if o.fecha else None,
            "es_online": o.es_online,
            "necesita_envio": o.necesita_envio,
            "ciudad": o.ciudad,
            "servicio": o.servicio,
            "archivos": adjuntos_list
        })
    return res

@app.post("/ordenes")
def crear_orden(o: dict, db: Session = Depends(get_db)):
    try:
        # Iniciamos contador en 1001
        max_num = db.query(func.max(Orden.numero_orden)).scalar() or 1000
        total = float(o.get("total") or 0)
        efe = float(o.get("abono_efectivo") or 0)
        tra = float(o.get("abono_transferencia") or 0)
        
        nueva = Orden(
            numero_orden=int(max_num) + 1,
            cliente=o.get("cliente"),
            telefono=o.get("telefono"),
            descripcion=o.get("descripcion"),
            total=total,
            abono_efectivo=efe,
            abono_transferencia=tra,
            saldo_pendiente=round(total - (efe + tra), 2),
            estado="Aprobación",
            es_online=bool(o.get("es_online", False)),
            necesita_envio=bool(o.get("necesita_envio", False)),
            ciudad=o.get("ciudad", ""),
            servicio=o.get("servicio", "")
        )
        db.add(nueva)
        db.commit()
        db.refresh(nueva)
        return {"status": "ok", "id": nueva.id, "numero_orden": nueva.numero_orden}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/ordenes/{orden_id}/upload")
async def subir_archivos(
    orden_id: int, 
    tipo: str = Form(...), 
    files: List[UploadFile] = File(...), 
    db: Session = Depends(get_db)
):
    orden = db.query(Orden).filter(Orden.id == orden_id).first()
    if not orden:
        raise HTTPException(status_code=404, detail="Orden no encontrada")

    for file in files:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        nombre_unico = f"{orden_id}_{tipo}_{timestamp}_{file.filename}"
        path = os.path.join(UPLOAD_DIR, nombre_unico)
        
        with open(path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        nuevo_adjunto = Archivo(
            orden_id=orden_id,
            nombre_original=file.filename,
            nombre_servidor=nombre_unico,
            tipo_categoria=tipo
        )
        db.add(nuevo_adjunto)
    
    db.commit()
    return {"status": "ok"}

@app.delete("/archivos/{archivo_id}")
async def eliminar_archivo(archivo_id: int, db: Session = Depends(get_db)):
    archivo = db.query(Archivo).filter(Archivo.id == archivo_id).first()
    if not archivo:
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    try:
        # Borrar del disco
        path_fisico = os.path.join(UPLOAD_DIR, archivo.nombre_servidor)
        if os.path.exists(path_fisico):
            os.remove(path_fisico)
        
        # Borrar de la DB
        db.delete(archivo)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Error al eliminar: {str(e)}")

@app.put("/ordenes/{orden_id}/update_status")
def actualizar_estado_orden(orden_id: int, data: EstadoUpdate, db: Session = Depends(get_db)):
    orden = db.query(Orden).filter(Orden.id == orden_id).first()
    if not orden: raise HTTPException(status_code=404)
    orden.estado = data.nuevo_estado
    db.commit()
    return {"status": "ok"}

@app.put("/ordenes/{orden_id}/update_data")
def actualizar_datos(orden_id: int, data: OrdenUpdate, db: Session = Depends(get_db)):
    orden = db.query(Orden).filter(Orden.id == orden_id).first()
    if not orden: raise HTTPException(status_code=404)
    
    orden.cliente = data.cliente
    orden.telefono = data.telefono
    orden.descripcion = data.descripcion
    orden.total = data.total
    orden.abono_efectivo = data.abono_efectivo
    orden.abono_transferencia = data.abono_transferencia
    orden.saldo_pendiente = round(data.total - (data.abono_efectivo + data.abono_transferencia), 2)
    db.commit()
    return {"status": "ok"}

@app.put("/ordenes/{orden_id}/pagar_saldo")
def liquidar_pago(orden_id: int, data: PagoUpdate, db: Session = Depends(get_db)):
    orden = db.query(Orden).filter(Orden.id == orden_id).first()
    if not orden: raise HTTPException(status_code=404)
    if data.metodo == "efectivo":
        orden.abono_efectivo += orden.saldo_pendiente
    else:
        orden.abono_transferencia += orden.saldo_pendiente
    orden.saldo_pendiente = 0
    db.commit()
    return {"status": "ok"}

@app.delete("/ordenes/{orden_id}")
def eliminar_orden(orden_id: int, db: Session = Depends(get_db)):
    orden = db.query(Orden).filter(Orden.id == orden_id).first()
    if not orden: raise HTTPException(status_code=404)
    
    # Borrar archivos físicos del servidor antes de borrar la orden
    for adjunto in orden.adjuntos:
        path = os.path.join(UPLOAD_DIR, adjunto.nombre_servidor)
        if os.path.exists(path):
            os.remove(path)
            
    db.delete(orden)
    db.commit()
    return {"status": "ok"}

@app.get("/ordenes/{orden_id}/pdf")
def generar_comprobante_pdf(orden_id: int, db: Session = Depends(get_db)):
    orden = db.query(Orden).filter(Orden.id == orden_id).first()
    if not orden: raise HTTPException(status_code=404)
    
    pdf = FPDF()
    pdf.add_page()
    pdf.set_fill_color(56, 189, 248) 
    pdf.rect(0, 0, 210, 35, 'F')
    pdf.set_font("Arial", 'B', 22)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 15, "INNOVAPIXEL ECUADOR", ln=True, align='C')
    pdf.set_font("Arial", '', 12)
    pdf.cell(0, 5, f"Orden de Trabajo # {orden.numero_orden}", ln=True, align='C')
    pdf.ln(20)
    
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(40, 10, "CLIENTE:", 0)
    pdf.set_font("Arial", '', 11)
    pdf.cell(0, 10, str(orden.cliente).upper(), ln=True)
    
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(40, 10, "DESCRIPCION:", 0)
    pdf.set_font("Arial", '', 11)
    pdf.multi_cell(0, 8, str(orden.descripcion))
    
    pdf.ln(10)
    pdf.set_font("Arial", 'B', 11)
    pdf.cell(100, 10, "VALOR TOTAL:", 1)
    pdf.cell(0, 10, f"$ {orden.total:.2f}", 1, ln=True, align='R')
    pdf.cell(100, 10, "SALDO PENDIENTE:", 1)
    pdf.set_text_color(239, 68, 68)
    pdf.cell(0, 10, f"$ {orden.saldo_pendiente:.2f}", 1, ln=True, align='R')
    
    pdf_output = bytes(pdf.output(dest='S'))
    return Response(
        content=pdf_output,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=OT_{orden.numero_orden}.pdf"}
    )

@app.post("/redes/bulk")
def importar_bulk(data: BulkRedes, db: Session = Depends(get_db)):
    max_num = db.query(func.max(Orden.numero_orden)).scalar() or 1000
    for i, o in enumerate(data.ordenes):
        total = float(o.get("total", 0))
        nueva_orden = Orden(
            numero_orden=max_num + (i + 1),
            cliente=o.get("cliente"),
            telefono=o.get("telefono", ""),
            descripcion=o.get("descripcion", "Importado de Redes"),
            total=total,
            saldo_pendiente=total,
            estado="Aprobación",
            es_online=True
        )
        db.add(nueva_orden)
    db.commit()
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=3000)

    ###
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
    cliente: "", telefono: "", descripcion: "", total: 0, 
    abono_efectivo: 0, abono_transferencia: 0, es_online: false,
    servicio: "", necesita_envio: false, ciudad: ""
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
      await cargarDatos();
      const res = await axios.get(`${API_URL}/ordenes`);
      setSelectedOrden(res.data.find(o => o.id === selectedOrden.id));
    } catch (e) { alert("Error al subir."); }
    finally { setUploading(false); }
  };

  const handleDeleteFile = async (fileId) => {
    if (!window.confirm("¿Eliminar este archivo permanentemente?")) return;
    try {
      await axios.delete(`${API_URL}/archivos/${fileId}`);
      const res = await axios.get(`${API_URL}/ordenes`);
      setSelectedOrden(res.data.find(o => o.id === selectedOrden.id));
      cargarDatos();
    } catch (e) { alert("No se pudo eliminar."); }
  };

  const onDragEnd = async (result) => {
    if (user?.role === 'lector') return;
    const { destination, source, draggableId } = result;
    if (!destination || (destination.droppableId === source.droppableId && destination.index === source.index)) return;

    const nuevaCol = KANBAN_COLUMNS.find(c => c.id === destination.droppableId);
    const nuevoEstado = nuevaCol.status;

    const nuevasOrdenes = Array.from(ordenes);
    const ordenIndex = nuevasOrdenes.findIndex(o => o.id === parseInt(draggableId));
    if (ordenIndex !== -1) {
      nuevasOrdenes[ordenIndex].estado = nuevoEstado;
      setOrdenes(nuevasOrdenes);
    }

    try {
      await axios.put(`${API_URL}/ordenes/${draggableId}/update_status`, { nuevo_estado: nuevoEstado });
    } catch (e) { cargarDatos(); }
  };

  const handleDescargarPDF = async (id, numero_orden) => {
    try {
      const res = await axios.get(`${API_URL}/ordenes/${id}/pdf`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `${numero_orden}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (e) { alert("Error al generar PDF."); }
  };

  const handleGuardar = async (datosForm) => {
    try {
      if (datosForm.id) {
        await axios.put(`${API_URL}/ordenes/${datosForm.id}/update_data`, datosForm);
      } else {
        const res = await axios.post(`${API_URL}/ordenes`, datosForm);
        if (res.data && window.confirm("¿Descargar comprobante?")) {
          handleDescargarPDF(res.data.id, res.data.numero_orden);
        }
      }
      cargarDatos();
      setShowForm(false);
    } catch (e) { alert("Error al guardar."); }
  };

  const handlePagarRapido = async (id, metodo) => {
    try {
      await axios.put(`${API_URL}/ordenes/${id}/pagar_saldo`, { metodo });
      cargarDatos();
    } catch (e) { alert("Error en el pago."); }
  };

  const handleEliminar = async (id) => {
    if (window.confirm("¿Anular definitivamente?")) {
      await axios.delete(`${API_URL}/ordenes/${id}`);
      cargarDatos();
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
                          <a href={`${API_URL}${file.url}`} target="_blank" rel="noreferrer" style={{ color: '#38bdf8' }}><Download size={14}/></a>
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

      <nav style={{
  ...styles.navbar, 
  display: 'flex', 
  justifyContent: 'space-between', 
  alignItems: 'center', 
  padding: '10px 25px', 
  background: 'white', 
  borderBottom: '1px solid #e2e8f0'
}}>
  {/* SECCIÓN IZQUIERDA: LOGO Y NUEVA ORDEN */}
  <div style={{display:'flex', alignItems:'center', gap:'20px'}}>
    <div style={{...styles.logo, fontSize: '22px', fontWeight: 'bold'}}>
      Innova<span style={{color:'#38bdf8'}}>Pixel</span>
    </div>
    
    {user.role === 'admin' && (
      <button 
        style={{
          ...styles.menuActive, 
          display: 'flex', 
          alignItems: 'center', 
          gap: '8px', 
          background: '#22c55e', 
          padding: '8px 16px', 
          borderRadius: '8px',
          color: 'white',
          border: 'none',
          fontWeight: 'bold',
          cursor: 'pointer'
        }} 
        onClick={() => { setForm(initialForm); setShowForm(true); }}
      >
        <Plus size={18}/> NUEVA ORDEN
      </button>
    )}
  </div>

  {/* SECCIÓN CENTRAL: BÚSQUEDA Y NAVEGACIÓN (ORDENES / FINANZAS) */}
  <div style={{display:'flex', alignItems:'center', gap:'20px'}}>
    <div style={{...styles.searchBox, display: 'flex', alignItems: 'center', background: '#f8fafc', padding: '6px 12px', borderRadius: '8px', border: '1px solid #e2e8f0'}}>
      <Search size={16} color="#94a3b8" />
      <input 
        style={{...styles.searchInput, border: 'none', background: 'transparent', marginLeft: '8px', outline: 'none', width: '200px'}} 
        placeholder="Buscar cliente o #..." 
        value={busqueda} 
        onChange={(e) => setBusqueda(e.target.value)} 
      />
    </div>

    {/* BOTONES TIPO PILLS */}
    <div style={{
      display: 'flex', 
      background: '#f1f5f9', 
      padding: '4px', 
      borderRadius: '10px', 
      gap: '4px'
    }}>
      <button 
        onClick={() => setTab('produccion')}
        style={{
          padding: '8px 20px',
          borderRadius: '8px',
          border: 'none',
          fontSize: '13px',
          fontWeight: 'bold',
          cursor: 'pointer',
          transition: 'all 0.2s',
          background: tab === 'produccion' ? '#38bdf8' : 'transparent',
          color: tab === 'produccion' ? 'white' : '#64748b',
          boxShadow: tab === 'produccion' ? '0 2px 4px rgba(0,0,0,0.1)' : 'none'
        }}
      >
        ORDENES
      </button>

      {user.role === 'admin' && (
        <button 
          onClick={() => setTab('finanzas')}
          style={{
            padding: '8px 20px',
            borderRadius: '8px',
            border: 'none',
            fontSize: '13px',
            fontWeight: 'bold',
            cursor: 'pointer',
            transition: 'all 0.2s',
            background: tab === 'finanzas' ? '#38bdf8' : 'transparent',
            color: tab === 'finanzas' ? 'white' : '#64748b',
            boxShadow: tab === 'finanzas' ? '0 2px 4px rgba(0,0,0,0.1)' : 'none'
          }}
        >
          FINANZAS
        </button>
      )}
    </div>
  </div>

  {/* SECCIÓN DERECHA: INFO DE ROL Y SALIDA */}
  <div style={{display:'flex', alignItems:'center', gap:'12px'}}>
    <div style={{
      display: 'flex',
      alignItems: 'center',
      gap: '6px',
      padding: '6px 12px',
      borderRadius: '8px',
      border: '2px solid',
      borderColor: user.role === 'admin' ? '#ef4444' : '#22c55e',
      background: 'white',
      color: '#000000', // TEXTO NEGRO
      fontWeight: '900', // MÁXIMA NEGRITA
      fontSize: '12px',
      cursor: 'default',
      letterSpacing: '0.5px'
    }}>
       {user.role === 'admin' ? <Shield size={14} color="#ef4444"/> : <HardHat size={14} color="#22c55e"/>} 
       {user.role.toUpperCase()}
    </div>
    
    <button 
      style={{
        padding: '6px 12px',
        borderRadius: '8px',
        border: '1px solid #cbd5e1',
        background: 'white',
        color: '#64748b',
        fontSize: '12px',
        fontWeight: 'bold',
        cursor: 'pointer',
        transition: 'all 0.2s'
      }} 
      onMouseOver={(e) => e.target.style.background = '#fef2f2'}
      onMouseOut={(e) => e.target.style.background = 'white'}
      onClick={() => setUser(null)}
    >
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