import React, { useState } from 'react';
import { Share2, Edit3, MessageCircle, Undo2, Trash2, Lock, Upload, FileText, Download, X } from 'lucide-react';
import axios from 'axios';
import { API_URL } from '../constants/config.js';
import { styles } from '../styles/componentStyles.js';
import { colors } from '../constants/colors.js';

const OrderItem = ({ o, getStateColor, getEntregaStatus, generarComprobantePDF, abrirEdicion, enviarWA, updateEstado, retrocederEstado, liquidarPago, anularOrden, guardarNotaRapida, cargarDatos, rol }) => {
  const delivery = getEntregaStatus(o.fecha_entrega, o.estado);
  const [subiendo, setSubiendo] = useState(false);

  const handleUpload = async (e) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    setSubiendo(true);
    const formData = new FormData();
    for (let i = 0; i < files.length; i++) { formData.append('files', files[i]); }
    try {
      await axios.post(`${API_URL}/ordenes/${o.id}/upload`, formData, { headers: { 'Content-Type': 'multipart/form-data' } });
      if (cargarDatos) await cargarDatos();
    } catch (error) { alert("No se pudo subir el archivo."); } 
    finally { setSubiendo(false); e.target.value = ""; }
  };

  const handleDeleteFile = async (filename) => {
    if (window.confirm("¿Eliminar archivo?")) {
      try { await axios.delete(`${API_URL}/ordenes/${o.id}/files/${filename}`); if (cargarDatos) await cargarDatos(); } 
      catch (error) { alert("Error al eliminar"); }
    }
  };

  return (
    <div style={{...styles.rowItem, opacity: o.estado === 'Anulado' ? 0.5 : 1, borderLeft: `5px solid ${getStateColor(o.estado)}`}}>
      <div style={{width:'160px'}}>
        <div style={styles.orderNum}>#{o.numero_orden}</div>
        <div style={{fontWeight:'bold', fontSize:'13px', marginTop:'5px', color:'white'}}>{o.cliente}</div>
        <div style={{ display:'flex', alignItems:'center', gap:'4px', marginTop:'6px', color: delivery.color, fontSize:'11px', fontWeight:'bold', background: `${delivery.color}15`, padding: '4px 8px', borderRadius: '6px', width: 'fit-content' }}>
          {delivery.icon} {delivery.label}
        </div>
        <div style={{fontSize:'10px', color:colors.muted, marginTop:'4px'}}>Creación: {new Date(o.fecha).toLocaleDateString()}</div>
      </div>

      <div style={{flex:1, padding:'0 10px'}}>
        <div style={{backgroundColor: getStateColor(o.estado), color:'white', padding:'2px 8px', borderRadius:'6px', fontSize:'10px', display:'inline-block', marginBottom:'5px'}}>{o.estado.toUpperCase()}</div>
        <div style={{color:'#94a3b8', fontSize:'12px', fontWeight:'bold'}}>{o.descripcion}</div>
      </div>

      <div style={{flex:1.2, padding:'0 10px', borderLeft:`1px solid ${colors.border}`, display:'flex', flexDirection:'column', gap:'8px'}}>
        <div>
          <div style={{fontSize:'10px', color:colors.pixel, marginBottom:'3px'}}>DETALLES TÉCNICOS:</div>
          <textarea defaultValue={o.notas || ""} onBlur={(e)=>guardarNotaRapida(o.id, e.target.value)} placeholder="Notas..." style={styles.inlineNote} />
        </div>
        <div style={{background:'rgba(255,255,255,0.03)', borderRadius:'6px', padding:'6px', border:`1px dashed ${colors.border}`}}>
          <div style={{display:'flex', justifyContent:'space-between', alignItems:'center', marginBottom:'5px'}}>
            <span style={{fontSize:'9px', color:colors.muted, fontWeight:'bold'}}>ARCHIVOS</span>
            <label style={{cursor: subiendo ? 'not-allowed' : 'pointer', color: colors.pixel, fontSize:'10px', display:'flex', alignItems:'center', gap:'3px'}}>
              <Upload size={12}/> {subiendo ? '...' : 'Subir'}
              <input type="file" multiple onChange={handleUpload} style={{display:'none'}} disabled={subiendo}/>
            </label>
          </div>
          <div style={{display:'flex', flexWrap:'wrap', gap:'4px'}}>
            {o.archivos && Array.isArray(o.archivos) && o.archivos.map((file, idx) => (
              <div key={idx} style={{display:'flex', alignItems:'center', background:'rgba(0,0,0,0.3)', padding:'2px 6px', borderRadius:'4px', gap:'5px', border:`1px solid ${colors.border}`}}>
                <FileText size={10} color={colors.muted}/><span style={{fontSize:'9px', color:'white', maxWidth:'80px', overflow:'hidden', textOverflow:'ellipsis', whiteSpace:'nowrap'}}>{file.split('_').slice(2).join('_')}</span>
                <a href={`${API_URL}/uploads/${file}`} target="_blank" rel="noreferrer" style={{color:colors.success}}><Download size={10}/></a>
                <button onClick={()=>handleDeleteFile(file)} style={{background:'none', border:'none', color:colors.danger, cursor:'pointer'}}><X size={10}/></button>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div style={styles.saldoCol}>
        <div style={{fontSize:'14px', fontWeight:'bold', color:o.saldo_pendiente>0?colors.danger:colors.success, marginBottom:'5px'}}>${o.saldo_pendiente.toFixed(2)}</div>
        <button onClick={()=>generarComprobantePDF(o)} style={{...styles.btnOpt, color:colors.success, borderColor:colors.success}}><Share2 size={12}/> PDF</button>
        <button onClick={()=>abrirEdicion(o)} style={{...styles.btnOpt, color:colors.warning, borderColor:colors.warning, marginTop:'4px'}}><Edit3 size={12}/> Editar</button>
      </div>

      <div style={{width:'180px', display:'flex', flexDirection:'column', gap:'5px'}}>
        {o.estado === 'Diseño' && <button onClick={()=>enviarWA(o, 'diseno')} style={{...styles.btnAct, background: getStateColor(o.estado)}}>Enviar Diseño</button>}
        {o.estado === 'Esperando Aprobación' && <button onClick={()=>updateEstado(o.id, 'Aprobado')} style={{...styles.btnAct, background: getStateColor(o.estado)}}>¿Aprobar?</button>}
        {o.estado === 'Aprobado' && <button onClick={()=>updateEstado(o.id, 'En Producción')} style={{...styles.btnAct, background: getStateColor(o.estado)}}>A Producción</button>}
        {o.estado === 'En Producción' && <button onClick={()=>enviarWA(o, 'listo')} style={{...styles.btnAct, background: getStateColor(o.estado)}}>Listo & Avisar</button>}
        {o.estado === 'Finalizado' && <button onClick={()=>updateEstado(o.id, 'Entregado')} style={{...styles.btnAct, background: getStateColor(o.estado)}}>Entregar</button>}
        <div style={styles.toolsRow}>
          <button onClick={()=>window.open(`https://wa.me/${o.telefono}`)} style={styles.btnTool}><MessageCircle size={14} color={colors.success}/></button>
          <button onClick={()=>retrocederEstado(o)} style={styles.btnTool}><Undo2 size={14}/></button>
          {o.saldo_pendiente > 0 && o.estado !== 'Anulado' && (
            <><button onClick={()=>liquidarPago(o, 'efectivo')} style={{...styles.btnPay, color:colors.success, borderColor:colors.success}}>$Efe</button>
            <button onClick={()=>liquidarPago(o, 'transferencia')} style={{...styles.btnPay, color:colors.pixel, borderColor:colors.pixel}}>$Tra</button></>
          )}
          {rol === 'admin' ? <button onClick={()=>anularOrden(o)} style={{...styles.btnTool, borderColor:colors.danger}}><Trash2 size={14} color={colors.danger}/></button> : <Lock size={12} color={colors.muted}/>}
        </div>
      </div>
    </div>
  );
};
export default OrderItem;