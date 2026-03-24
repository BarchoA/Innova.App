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
import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";
import { ChevronLeft, ChevronRight, Calendar, AlertCircle, Clock, CalendarClock, CheckCircle2, X } from 'lucide-react';

import { API_URL, ESTADOS_LISTA } from './constants/config.js';
import { colors } from './constants/colors.js';
import { injectGlobalStyles } from './styles/globalStyles.js';
import { styles } from './styles/componentStyles.js';

import Navbar from './components/Navbar.jsx';
import OrderForm from './components/OrderForm.jsx';
import OrderItem from './components/OrderItem.jsx';
import FinanceTable from './components/FinanceTable.jsx';
import { AuthModal, EditModal } from './components/Modals.jsx';

injectGlobalStyles();

function App() {
  const [rol, setRol] = useState('disenador'); 
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [passInput, setPassInput] = useState("");
  const [tab, setTab] = useState('produccion');
  const [ordenes, setOrdenes] = useState([]);
  const [busqueda, setBusqueda] = useState("");
  const [filtroEstado, setFiltroEstado] = useState([]); 
  const [filtroFinanzas, setFiltroFinanzas] = useState("Todos");
  const [paginaActual, setPaginaActual] = useState(1);
  const ordenesPorPagina = 10;
  
  const [filtroTipoFinanzas, setFiltroTipoFinanzas] = useState(['Producción', 'Online']);
  const [modalOpen, setModalOpen] = useState(false);
  const [ordenSeleccionada, setOrdenSeleccionada] = useState(null);
  
  const [editForm, setEditForm] = useState({ 
    cliente: '', telefono: '', descripcion: '', 
    servicio: '', necesita_envio: false, ciudad: '', es_online: false 
  });
  
  const [form, setForm] = useState({ 
    cliente:'', telefono:'', descripcion:'', total:'', abono_efectivo:'', abono_transferencia:'', fecha_entrega:'',
    es_online: false, necesita_envio: false, ciudad: '', servicio: '' 
  });

  useEffect(() => {
    setForm(f => ({...f, es_online: tab === 'online'}));
    setPaginaActual(1);
    setFiltroEstado([]); 
  }, [tab]);

  const cargarDatos = async () => {
    try {
      const resO = await axios.get(`${API_URL}/ordenes/`); 
      setOrdenes(resO.data);
    } catch (e) { console.error(e); }
  };

  useEffect(() => { cargarDatos(); }, [tab]);

  const abrirEdicion = (o) => {
    setOrdenSeleccionada(o);
    setEditForm({
      cliente: o.cliente,
      telefono: o.telefono,
      descripcion: o.descripcion,
      servicio: o.servicio || '',
      necesita_envio: o.necesita_envio === 1 || o.necesita_envio === true,
      ciudad: o.ciudad || '',
      es_online: (o.es_online === true || o.es_online === 1 || o.es_online === "true")
    });
    setModalOpen(true);
  };

  const handleUpdateData = async () => {
    try {
      const payload = { ...editForm, necesita_envio: editForm.necesita_envio ? 1 : 0 };
      await axios.put(`${API_URL}/ordenes/${ordenSeleccionada.id}/update_data`, payload);
      setModalOpen(false);
      cargarDatos();
    } catch (e) { 
      console.error(e);
      alert("Error al actualizar");
    }
  };

  const generarComprobantePDF = (o) => {
    const doc = new jsPDF();
    const pageWidth = doc.internal.pageSize.getWidth();
    const pageHeight = doc.internal.pageSize.getHeight();
    const esOnline = (o.es_online === true || o.es_online === 1 || o.es_online === "true");

    // --- CABECERA ---
    doc.setFillColor(15, 23, 42); 
    doc.rect(0, 0, pageWidth, 50, 'F');
    
    doc.setTextColor(34, 211, 238); 
    doc.setFontSize(28);
    doc.setFont("helvetica", "bold");
    doc.text("InnovaPixel", 20, 30);
    
    doc.setTextColor(255, 255, 255);
    doc.setFontSize(10);
    doc.setFont("helvetica", "normal");
    doc.text("AGENCIA CREATIVA & PUBLICIDAD", 20, 38);

    doc.setFontSize(24);
    doc.text(`#${o.numero_orden}`, pageWidth - 20, 32, { align: "right" });

    // --- INFO CLIENTE ---
    doc.setTextColor(50, 50, 50);
    doc.setFontSize(10);
    doc.text("DATOS DEL CLIENTE / SERVICIO", 20, 65);
    doc.setDrawColor(34, 211, 238);
    doc.setLineWidth(1);
    doc.line(20, 67, 90, 67);

    doc.setFontSize(11);
    doc.setTextColor(0, 0, 0);
    doc.setFont("helvetica", "bold");
    doc.text(`Cliente:`, 20, 75);
    doc.setFont("helvetica", "normal");
    doc.text(`${o.cliente}`, 50, 75);

    doc.setFont("helvetica", "bold");
    doc.text(`WhatsApp:`, 20, 82);
    doc.setFont("helvetica", "normal");
    doc.text(`${o.telefono}`, 50, 82);

    doc.setFont("helvetica", "bold");
    doc.text(`Fecha:`, 20, 89);
    doc.setFont("helvetica", "normal");
    doc.text(`${new Date(o.fecha).toLocaleDateString()}`, 50, 89);
    
    if (esOnline) {
      doc.setFont("helvetica", "bold");
      doc.text(`Servicio:`, 115, 75);
      doc.setFont("helvetica", "normal");
      doc.text(`${o.servicio}`, 145, 75);

      doc.setFont("helvetica", "bold");
      doc.text(`Destino:`, 115, 82);
      doc.setFont("helvetica", "normal");
      doc.text(`${o.necesita_envio ? o.ciudad : 'Retiro en Local'}`, 145, 82);
    }

    // --- TABLA CENTRAL (CORREGIDA) ---
    autoTable(doc, {
      startY: 100,
      head: [['DESCRIPCIÓN DEL TRABAJO', 'SUBTOTAL']],
      body: [[o.descripcion, `$ ${o.total.toFixed(2)}` ]], // Espacio entre $ y el número
      headStyles: { fillColor: [15, 23, 42], textColor: [255, 255, 255], fontStyle: 'bold', halign: 'center' },
      bodyStyles: { fontSize: 11, cellPadding: 8, textColor: [30, 30, 30] },
      columnStyles: { 
        0: { cellWidth: 130 }, // Reducimos un poco la descripción
        1: { cellWidth: 45, halign: 'right', fontStyle: 'bold' } // Aumentamos a 45 para que entre en una línea
      },
      theme: 'grid'
    });

    // --- BLOQUE DE TOTALES (INFERIOR) ---
    const totalBoxY = pageHeight - 90; 
    const labelX = 120;
    const valueX = pageWidth - 20;

    doc.setFillColor(248, 250, 252);
    doc.roundedRect(110, totalBoxY - 8, 85, 45, 3, 3, 'F');

    doc.setFontSize(13);
    doc.setFont("helvetica", "bold");
    doc.setTextColor(15, 23, 42);
    doc.text("TOTAL PEDIDO:", labelX, totalBoxY);
    doc.setTextColor(34, 211, 238);
    doc.text(`$ ${o.total.toFixed(2)}`, valueX, totalBoxY, { align: "right" });

    doc.setFontSize(11);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(100, 100, 100);
    doc.text("Abono Efectivo:", labelX, totalBoxY + 10);
    doc.setTextColor(22, 163, 74);
    doc.text(`$ ${(o.abono_efectivo || 0).toFixed(2)}`, valueX, totalBoxY + 10, { align: "right" });

    doc.setTextColor(100, 100, 100);
    doc.text("Abono Transferencia:", labelX, totalBoxY + 18);
    doc.setTextColor(22, 163, 74);
    doc.text(`$ ${(o.abono_transferencia || 0).toFixed(2)}`, valueX, totalBoxY + 18, { align: "right" });

    doc.setDrawColor(220, 220, 220);
    doc.line(115, totalBoxY + 22, valueX, totalBoxY + 22);

    doc.setFontSize(14);
    doc.setFont("helvetica", "bold");
    doc.setTextColor(15, 23, 42);
    doc.text("SALDO PENDIENTE:", labelX, totalBoxY + 30);
    const colorSaldo = o.saldo_pendiente > 0 ? [249, 115, 22] : [22, 163, 74];
    doc.setTextColor(colorSaldo[0], colorSaldo[1], colorSaldo[2]);
    doc.text(`$ ${o.saldo_pendiente.toFixed(2)}`, valueX, totalBoxY + 30, { align: "right" });

    // --- NOTA DE RESPALDO ---
    doc.setFontSize(10);
    doc.setFont("helvetica", "bold");
    doc.setTextColor(15, 23, 42);
    doc.text("NOTA IMPORTANTE:", 20, pageHeight - 50);
    doc.setFont("helvetica", "normal");
    doc.setTextColor(70, 70, 70);
    doc.text("Este documento sirve como respaldo de su orden y abonos realizados.", 20, pageHeight - 44);
    doc.text("Por favor, conserve este comprobante para retirar su pedido.", 20, pageHeight - 39);

    // --- FOOTER ---
    doc.setFillColor(15, 23, 42);
    doc.rect(0, pageHeight - 25, pageWidth, 25, 'F');
    
    doc.setTextColor(255, 255, 255);
    doc.setFontSize(9);
    doc.setFont("helvetica", "bold");
    doc.text("InnovaPixel - Agencia Creativa", pageWidth / 2, pageHeight - 15, { align: "center" });
    doc.setFont("helvetica", "normal");
    doc.setTextColor(180, 180, 180);
    doc.text("Quito, Ecuador | WhatsApp: +593 9X XXX XXXX | @innovapixel.ec", pageWidth / 2, pageHeight - 10, { align: "center" });

    doc.save(`InnovaPixel_Orden_${o.numero_orden}.pdf`);
  };

  const confirmarPassword = () => {
    if (passInput === "alicia1966") {
      setRol('admin'); setShowAuthModal(false); setPassInput("");
    } else { alert("Contraseña incorrecta"); }
  };

  const getStateColor = (estado) => {
    switch(estado) {
      case 'Diseño': return colors.info;
      case 'Esperando Aprobación': return colors.warning;
      case 'Aprobado': return colors.success;
      case 'En Producción': return colors.warning;
      case 'Finalizado': return colors.innova;
      case 'Entregado': return colors.deliveryOk;
      case 'Anulado': return colors.danger;
      default: return colors.border;
    }
  };

  const getCountByEstado = (est) => {
    return ordenes.filter(o => {
      const esOnlineReal = (o.es_online === true || o.es_online === 1 || o.es_online === "true");
      if (tab === 'online' && !esOnlineReal) return false;
      if (tab === 'produccion' && esOnlineReal) return false;
      return o.estado === est;
    }).length;
  };

  const toggleFiltroEstado = (est) => {
    setPaginaActual(1);
    if (est === "Todos") { setFiltroEstado([]); return; }
    if (filtroEstado.includes(est)) {
      setFiltroEstado(filtroEstado.filter(f => f !== est));
    } else {
      setFiltroEstado([...filtroEstado, est]);
    }
  };

  const getEntregaStatus = (fechaEntrega, estado) => {
    if (!fechaEntrega) return { label: "Sin fecha", color: colors.muted, icon: <Calendar size={12}/> };
    if (estado === 'Entregado') return { label: "Entregado", color: colors.deliveryOk, icon: <CheckCircle2 size={12}/> };
    if (estado === 'Anulado') return { label: "Cancelado", color: colors.muted, icon: <X size={12}/> };
    const [year, month, day] = fechaEntrega.split('-').map(Number);
    const entrega = new Date(year, month - 1, day);
    const hoy = new Date();
    hoy.setHours(0,0,0,0); entrega.setHours(0,0,0,0);
    const diffDays = Math.round((entrega.getTime() - hoy.getTime()) / (1000 * 60 * 60 * 24));
    if (diffDays < 0) return { label: `Atrasado ${Math.abs(diffDays)}d`, color: colors.danger, icon: <AlertCircle size={12}/> };
    if (diffDays === 0) return { label: "¡HOY!", color: colors.warning, icon: <Clock size={12}/> };
    if (diffDays === 1) return { label: "Mañana", color: colors.pixel, icon: <CalendarClock size={12}/> };
    return { label: `En ${diffDays} días`, color: colors.muted, icon: <Calendar size={12}/> };
  };

  const updateEstado = async (id, nuevo) => {
    await axios.put(`${API_URL}/ordenes/${id}/estado`, { nuevo_estado: nuevo });
    cargarDatos();
  };

  const retrocederEstado = (o) => {
    const flujo = ['Diseño', 'Esperando Aprobación', 'Aprobado', 'En Producción', 'Finalizado', 'Entregado'];
    const idx = flujo.indexOf(o.estado);
    if (idx > 0) updateEstado(o.id, flujo[idx - 1]);
  };

  const enviarWA = (o, tipo) => {
    const eParty = String.fromCodePoint(0x1F389);
    const eSparkles = String.fromCodePoint(0x2728);
    const eMoney = String.fromCodePoint(0x1F4B0);
    const eTruck = String.fromCodePoint(0x1F69A);
    const eHeart = String.fromCodePoint(0x1F499);
    const ePalette = String.fromCodePoint(0x1F3A8);
    const eRocket = String.fromCodePoint(0x1F680);

    let mensajeRaw = "";
    if (tipo === 'diseno') {
      mensajeRaw = `${ePalette} *¡Tu diseño está listo!* \n\nHola *${o.cliente}*, revisa la propuesta para la orden *#${o.numero_orden}* ${eSparkles}. Una vez aprobado, pasamos a producción ${eRocket}.`;
    } else {
      mensajeRaw = `${eParty} *¡Buenas noticias!* \n\nHola *${o.cliente}*, tu pedido *#${o.numero_orden}* está listo ${eSparkles}. \n\n${eMoney} *Saldo pendiente:* $${o.saldo_pendiente.toFixed(2)} \n\n*¡Gracias por confiar en InnovaPixel! ${eHeart}*`;
    }

    const telefonoLimpio = String(o.telefono).replace(/\D/g, '');
    const mensajeCodificado = encodeURIComponent(mensajeRaw);
    const url = `https://api.whatsapp.com/send?phone=${telefonoLimpio}&text=${mensajeCodificado}`;
    
    // 1. Abrimos la pestaña
    const win = window.open(url, '_blank');

    // 2. Lógica de cierre forzado
    if (win) {
      setTimeout(() => {
        if (!win.closed) {
          // TRUCO FINAL: Redirigimos a 'about:blank' antes de cerrar
          // Esto limpia cualquier proceso pendiente y permite el close()
          try {
            win.location.href = "about:blank"; 
            setTimeout(() => {
              win.close();
            }, 100);
          } catch (e) {
            console.warn("Fallo el autocierre");
          }
        }
      }, 4000); // Subimos a 4 segundos para estar 100% seguros
    }

    // Actualización de estados
    if (tipo === 'diseno') {
      updateEstado(o.id, 'Esperando Aprobación');
    } else if (o.estado === 'En Producción') {
      updateEstado(o.id, 'Finalizado');
    }
  };

  const liquidarPago = async (o, metodo) => {
    if (window.confirm(`¿Cobrar saldo mediante ${metodo}?`)) {
      await axios.put(`${API_URL}/ordenes/${o.id}/pagar_saldo`, { metodo });
      cargarDatos();
    }
  };

  const anularOrden = async (o) => {
    if (window.confirm(`¿Anular orden #${o.numero_orden}?`)) updateEstado(o.id, 'Anulado');
  };

  const guardarNotaRapida = async (id, nota) => {
    await axios.put(`${API_URL}/ordenes/${id}/notas`, { notas: nota });
    cargarDatos();
  };

  const balanceDinamico = {
    efectivo: ordenes.filter(o => o.estado !== 'Anulado' && filtroTipoFinanzas.includes((o.es_online === true || o.es_online === 1 || o.es_online === "true") ? 'Online' : 'Producción')).reduce((acc, o) => acc + (o.abono_efectivo || 0), 0),
    bancos: ordenes.filter(o => o.estado !== 'Anulado' && filtroTipoFinanzas.includes((o.es_online === true || o.es_online === 1 || o.es_online === "true") ? 'Online' : 'Producción')).reduce((acc, o) => acc + (o.abono_transferencia || 0), 0),
    por_cobrar: ordenes.filter(o => o.estado !== 'Anulado' && filtroTipoFinanzas.includes((o.es_online === true || o.es_online === 1 || o.es_online === "true") ? 'Online' : 'Producción')).reduce((acc, o) => acc + (o.saldo_pendiente || 0), 0)
  };

  const getTopClientesDinamico = () => {
    const clientesMap = {};
    ordenes.filter(o => o.estado !== 'Anulado' && filtroTipoFinanzas.includes((o.es_online === true || o.es_online === 1 || o.es_online === "true") ? 'Online' : 'Producción')).forEach(o => {
      clientesMap[o.cliente] = (clientesMap[o.cliente] || 0) + o.total;
    });
    return Object.keys(clientesMap).map(name => ({ name, total: clientesMap[name] })).sort((a,b)=>b.total-a.total).slice(0,5);
  };

  const filtradasProduccion = ordenes.filter(o => {
    const matchB = o.cliente.toLowerCase().includes(busqueda.toLowerCase()) || String(o.numero_orden).includes(busqueda);
    const matchE = filtroEstado.length === 0 || filtroEstado.includes(o.estado);
    const esOnlineReal = (o.es_online === true || o.es_online === 1 || o.es_online === "true");
    if (tab === 'online') return matchB && matchE && esOnlineReal;
    if (tab === 'produccion') return matchB && matchE && !esOnlineReal;
    return false;
  });

  const filtradasFinanzas = ordenes.filter(o => {
    if (o.estado === 'Anulado') return false;
    const matchB = o.cliente.toLowerCase().includes(busqueda.toLowerCase()) || String(o.numero_orden).includes(busqueda);
    const esOnlineReal = (o.es_online === true || o.es_online === 1 || o.es_online === "true");
    const tipoLabel = esOnlineReal ? 'Online' : 'Producción';
    if (!filtroTipoFinanzas.includes(tipoLabel) || !matchB) return false;
    if (filtroFinanzas === "Efectivo") return o.abono_efectivo > 0;
    if (filtroFinanzas === "Transferencia") return o.abono_transferencia > 0;
    if (filtroFinanzas === "Pendiente") return o.saldo_pendiente > 0;
    return true;
  });

  const paginadas = (tab === 'finanzas' ? filtradasFinanzas : filtradasProduccion).slice((paginaActual - 1) * ordenesPorPagina, paginaActual * ordenesPorPagina);
  const totalPaginas = Math.ceil((tab === 'finanzas' ? filtradasFinanzas : filtradasProduccion).length / ordenesPorPagina);

  return (
    <div className="app-viewport">
      <div className="main-content-wrapper">
        <Navbar rol={rol} setRol={setRol} tab={tab} setTab={setTab} setBusqueda={setBusqueda} setPaginaActual={setPaginaActual} intentarAccesoAdmin={()=>setShowAuthModal(true)} />

        {tab === 'finanzas' ? (
          <FinanceTable balance={balanceDinamico} getTopClientes={getTopClientesDinamico} filtroFinanzas={filtroFinanzas} setFiltroFinanzas={setFiltroFinanzas} paginadas={paginadas} paginaActual={paginaActual} setPaginaActual={setPaginaActual} totalPaginas={totalPaginas} filtroTipoFinanzas={filtroTipoFinanzas} setFiltroTipoFinanzas={setFiltroTipoFinanzas} />
        ) : (
          <div style={styles.contentLayout}>
            <OrderForm 
  form={form} 
  setForm={setForm} 
  setOrdenSeleccionada={setOrdenSeleccionada} // <--- FALTA ESTA LÍNEA
  handleGuardar={async(e)=>{
    e.preventDefault(); 
    await axios.post(`${API_URL}/ordenes/`, {...form, es_online: tab==='online'}); 
    cargarDatos();
  }} 
/>
            <main style={styles.mainTable}>
              <div style={{marginBottom:'15px'}}>
                <div style={{...styles.filterRow, padding:'10px', gap:'10px'}}>
                  <button onClick={()=>toggleFiltroEstado("Todos")} style={{...styles.filterEstadoBtn, background: filtroEstado.length === 0 ? colors.innova : colors.card, border:`1px solid ${colors.innova}`}}>
                    Todos <span style={styles.filterBadge}>{filtradasProduccion.length}</span>
                  </button>
                  {ESTADOS_LISTA.map(est=>{
                    const color = getStateColor(est);
                    const activo = filtroEstado.includes(est);
                    return (
                      <button key={est} onClick={()=>toggleFiltroEstado(est)} style={{...styles.filterEstadoBtn, background: activo ? color : colors.card, border:`1px solid ${color}`}}>
                        {est} <span style={{...styles.filterBadge, background: activo ? 'rgba(0,0,0,0.3)' : color}}>{getCountByEstado(est)}</span>
                      </button>
                    )
                  })}
                </div>
              </div>

              {paginadas.map(o => (
                <OrderItem key={o.id} o={o} rol={rol} cargarDatos={cargarDatos} getStateColor={getStateColor} getEntregaStatus={getEntregaStatus} generarComprobantePDF={generarComprobantePDF} updateEstado={updateEstado} retrocederEstado={retrocederEstado} enviarWA={enviarWA} liquidarPago={liquidarPago} anularOrden={anularOrden} guardarNotaRapida={guardarNotaRapida} abrirEdicion={abrirEdicion} />
              ))}
              <div style={styles.pagination}>
                <button disabled={paginaActual === 1} onClick={()=>setPaginaActual(p=>p-1)} style={styles.pageBtn}><ChevronLeft size={16}/></button>
                <span>Página {paginaActual} de {totalPaginas || 1}</span>
                <button disabled={paginaActual >= totalPaginas} onClick={()=>setPaginaActual(p=>p+1)} style={styles.pageBtn}><ChevronRight size={16}/></button>
              </div>
            </main>
          </div>
        )}

        <AuthModal showAuthModal={showAuthModal} passInput={passInput} setPassInput={setPassInput} setShowAuthModal={setShowAuthModal} confirmarPassword={confirmarPassword} />
        <EditModal modalOpen={modalOpen} setModalOpen={setModalOpen} editForm={editForm} setEditForm={setEditForm} handleUpdateData={handleUpdateData} />
      </div>
    </div>
  );
}
export default App;