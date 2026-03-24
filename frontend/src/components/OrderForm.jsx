import React from 'react';
import { styles } from '../styles/componentStyles';
import { DollarSign, User, FileText, Phone, CreditCard, Banknote, Save, Printer } from 'lucide-react';

const OrderForm = ({ form, setForm, handleGuardar }) => {
  
  const handleChange = (e) => {
    const { name, value, type } = e.target;
    const finalValue = type === 'number' ? parseFloat(value) || 0 : value;
    
    setForm(prev => {
      const newState = { ...prev, [name]: finalValue };
      // Cálculo automático del saldo pendiente
      newState.saldo_pendiente = Number((newState.total - (newState.abono_efectivo + newState.abono_transferencia)).toFixed(2));
      return newState;
    });
  };

  const inputGroupStyle = {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
    marginBottom: '12px'
  };

  const labelStyle = { 
    fontSize: '10px', 
    color: '#475569', 
    fontWeight: '900', 
    display: 'flex', 
    alignItems: 'center', 
    gap: '5px',
    letterSpacing: '0.8px',
    textTransform: 'uppercase'
  };

  const inputStyle = {
    backgroundColor: '#ffffff',
    border: '1px solid #e2e8f0',
    borderRadius: '10px',
    padding: '10px 14px',
    fontSize: '14px',
    color: '#1e293b',
    outline: 'none',
    transition: 'border-color 0.2s',
    width: '100%',
    boxSizing: 'border-box'
  };

  const saldo = Number((form.total - (form.abono_efectivo + form.abono_transferencia)).toFixed(2));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', padding: '10px' }}>
      
      {/* Sección Cliente y Descripción */}
      <div style={inputGroupStyle}>
        <label style={labelStyle}><User size={12}/> CLIENTE</label>
        <input 
          name="cliente" 
          value={form.cliente || ""} 
          onChange={handleChange} 
          style={{...inputStyle, fontWeight: '600'}} 
          placeholder="Nombre completo del cliente..." 
        />
      </div>

      <div style={inputGroupStyle}>
        <label style={labelStyle}><FileText size={12}/> DETALLES DEL TRABAJO</label>
        <textarea 
          name="descripcion" 
          value={form.descripcion || ""} 
          onChange={handleChange} 
          style={{ ...inputStyle, height: '60px', resize: 'none', lineHeight: '1.4' }} 
          placeholder="Ej: 100 Tarjetas de presentación mate con barniz UV..." 
        />
      </div>

      {/* Fila: Total y Teléfono */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '15px', marginBottom: '15px' }}>
        <div style={inputGroupStyle}>
          <label style={labelStyle}><DollarSign size={12}/> TOTAL DE VENTA</label>
          <div style={{ position: 'relative' }}>
            <span style={{ position: 'absolute', left: '12px', top: '50%', transform: 'translateY(-50%)', fontWeight: 'bold', color: '#94a3b8' }}>$</span>
            <input 
              name="total" 
              type="number" 
              value={form.total || 0} 
              onChange={handleChange} 
              style={{ ...inputStyle, paddingLeft: '25px', fontWeight: '900', fontSize: '16px', color: '#0f172a' }} 
            />
          </div>
        </div>
        <div style={inputGroupStyle}>
          <label style={labelStyle}><Phone size={12}/> TELÉFONO</label>
          <input 
            name="telefono" 
            value={form.telefono || ""} 
            onChange={handleChange} 
            style={inputStyle} 
            placeholder="0999999999" 
          />
        </div>
      </div>

      {/* SECCIÓN DE PAGOS */}
      <div style={{ 
        background: '#f8fafc', 
        padding: '12px', 
        borderRadius: '14px', 
        border: '1px solid #e2e8f0' 
      }}>
        <p style={{ margin: '0 0 10px 0', fontSize: '9px', fontWeight: '900', color: '#94a3b8', textAlign: 'center', letterSpacing: '1px' }}>REGISTRO DE ABONOS</p>
        
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
          <div style={inputGroupStyle}>
            <label style={{ ...labelStyle, color: '#16a34a' }}><Banknote size={12}/> EFECTIVO</label>
            <input 
              name="abono_efectivo" 
              type="number" 
              value={form.abono_efectivo || 0} 
              onChange={handleChange} 
              style={{ ...inputStyle, border: '1px solid #dcfce7', color: '#166534', fontWeight: 'bold' }} 
            />
          </div>
          <div style={inputGroupStyle}>
            <label style={{ ...labelStyle, color: '#0284c7' }}><CreditCard size={12}/> TRANSFERENCIA</label>
            <input 
              name="abono_transferencia" 
              type="number" 
              value={form.abono_transferencia || 0} 
              onChange={handleChange} 
              style={{ ...inputStyle, border: '1px solid #e0f2fe', color: '#075985', fontWeight: 'bold' }} 
            />
          </div>
        </div>

        {/* Resumen de Saldo Dinámico */}
        <div style={{ 
          display: 'flex', 
          justifyContent: 'space-between', 
          alignItems: 'center',
          marginTop: '10px',
          padding: '12px',
          background: saldo > 0 ? '#fff1f2' : '#f0fdf4',
          borderRadius: '10px',
          border: `1px solid ${saldo > 0 ? '#fecaca' : '#bbf7d0'}`,
          transition: 'all 0.3s ease'
        }}>
          <div>
            <span style={{ fontSize: '10px', fontWeight: '900', color: '#64748b', display: 'block' }}>SALDO PENDIENTE</span>
            <span style={{ fontSize: '11px', color: saldo > 0 ? '#e11d48' : '#16a34a', fontWeight: 'bold' }}>
              {saldo > 0 ? '⚠️ Pago incompleto' : '✅ Pagado totalmente'}
            </span>
          </div>
          <span style={{ 
            fontSize: '20px', 
            fontWeight: '900', 
            color: saldo > 0 ? '#be123c' : '#15803d' 
          }}>
            ${saldo.toFixed(2)}
          </span>
        </div>
      </div>

      {/* Botón de Acción Principal */}
      <button 
        onClick={() => handleGuardar(form)} 
        onMouseOver={(e) => e.currentTarget.style.transform = 'translateY(-2px)'}
        onMouseOut={(e) => e.currentTarget.style.transform = 'translateY(0)'}
        style={{ 
          background: '#38bdf8',
          color: 'white',
          border: 'none',
          borderRadius: '12px',
          width: '100%', 
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center', 
          gap: '10px',
          marginTop: '15px', 
          height: '52px',
          fontSize: '14px',
          fontWeight: '900',
          cursor: 'pointer',
          transition: 'all 0.2s ease',
          boxShadow: '0 8px 20px -6px rgba(56, 189, 248, 0.6)'
        }}>
        {form.id ? <Save size={18}/> : <Printer size={18}/>}
        {form.id ? 'ACTUALIZAR DATOS' : 'CREAR ORDEN E IMPRIMIR'}
      </button>
    </div>
  );
};

export default OrderForm;