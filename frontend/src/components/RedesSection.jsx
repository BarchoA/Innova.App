import React, { useState } from 'react';
import { Upload, FileText, Save, Trash2 } from 'lucide-react';
import { colors } from '../constants/colors';
import axios from 'axios';

const RedesSection = ({ API_URL, cargarDatos }) => {
  const [file, setFile] = useState(null);
  const [previewData, setPreviewData] = useState([]); // Datos extraídos del PDF
  const [loading, setLoading] = useState(false);

  const handleUploadPDF = async () => {
    if (!file) return;
    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      // Esta ruta la crearemos en tu backend de Python
      const res = await axios.post(`${API_URL}/extract-pdf/`, formData);
      setPreviewData(res.data); 
    } catch (e) {
      alert("Error al leer el PDF");
    } finally {
      setLoading(false);
    }
  };

  const guardarOrdenesExtraidas = async () => {
    try {
      await axios.post(`${API_URL}/ordenes/bulk/`, { ordenes: previewData });
      alert("Órdenes de Redes guardadas correctamente");
      setPreviewData([]);
      cargarDatos(); // Refresca la lista principal
    } catch (e) {
      alert("Error al guardar en la base de datos");
    }
  };

  return (
    <div style={{ padding: '20px', color: 'white' }}>
      <div style={{ 
        border: `2px dashed ${colors.border}`, 
        padding: '40px', 
        textAlign: 'center', 
        borderRadius: '15px',
        background: 'rgba(255,255,255,0.02)' 
      }}>
        <input 
          type="file" 
          accept=".pdf" 
          onChange={(e) => setFile(e.target.files[0])} 
          style={{ display: 'none' }} 
          id="pdf-upload" 
        />
        <label htmlFor="pdf-upload" style={{ cursor: 'pointer' }}>
          <Upload size={48} color={colors.pixel} />
          <p>{file ? file.name : "Selecciona el PDF de órdenes (Clientify)"}</p>
        </label>
        {file && (
          <button 
            onClick={handleUploadPDF}
            style={{ background: colors.innova, border: 'none', padding: '10px 20px', borderRadius: '8px', color: 'white', marginTop: '10px' }}
          >
            {loading ? "Procesando..." : "Leer PDF"}
          </button>
        )}
      </div>

      {previewData.length > 0 && (
        <div style={{ marginTop: '30px' }}>
          <h3>Datos detectados:</h3>
          <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: '10px' }}>
            <thead>
              <tr style={{ borderBottom: `1px solid ${colors.border}`, textAlign: 'left', color: colors.muted }}>
                <th style={{ padding: '10px' }}>Cliente</th>
                <th>Descripción</th>
                <th>Total</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody>
              {previewData.map((item, idx) => (
                <tr key={idx} style={{ borderBottom: `1px solid ${colors.border}` }}>
                  <td style={{ padding: '10px' }}>{item.cliente}</td>
                  <td>{item.descripcion}</td>
                  <td>${item.total}</td>
                  <td><Trash2 size={16} color={colors.danger} cursor="pointer" onClick={() => setPreviewData(previewData.filter((_, i) => i !== idx))} /></td>
                </tr>
              ))}
            </tbody>
          </table>
          <button 
            onClick={guardarOrdenesExtraidas}
            style={{ 
              marginTop: '20px', 
              background: colors.success, 
              width: '100%', 
              padding: '15px', 
              border: 'none', 
              borderRadius: '10px', 
              color: 'white', 
              fontWeight: 'bold',
              display: 'flex',
              justifyContent: 'center',
              alignItems: 'center',
              gap: '10px'
            }}
          >
            <Save size={20} /> GUARDAR TODO EN PRODUCCIÓN
          </button>
        </div>
      )}
    </div>
  );
};

export default RedesSection;