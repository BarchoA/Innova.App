import React, { useMemo, useState } from 'react';
import { Wallet, Landmark, ReceiptText, Filter, User, Calendar } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts';

const FinanceTable = ({ ordenes }) => {
  const [clienteSel, setClienteSel] = useState("");
  const [filtroPago, setFiltroPago] = useState("Todos");

  // 1. LÓGICA DE FILTRADO DINÁMICO
  const ordenesFiltradas = useMemo(() => {
    return ordenes.filter(o => {
      const coincideCliente = clienteSel === "" || o.cliente === clienteSel;
      const coincidePago = 
        filtroPago === "Todos" || 
        (filtroPago === "Pendiente" && o.saldo_pendiente > 0) ||
        (filtroPago === "Pagado" && o.saldo_pendiente <= 0);
      
      return coincideCliente && coincidePago;
    });
  }, [ordenes, clienteSel, filtroPago]);

  // 2. BALANCES DINÁMICOS (Se actualizan según el filtro)
  const balance = useMemo(() => {
    return ordenesFiltradas.reduce((acc, o) => {
      acc.efectivo += (o.abono_efectivo || 0);
      acc.bancos += (o.abono_transferencia || 0);
      acc.por_cobrar += (o.saldo_pendiente || 0);
      acc.total_ventas += (o.total || 0);
      return acc;
    }, { efectivo: 0, bancos: 0, por_cobrar: 0, total_ventas: 0 });
  }, [ordenesFiltradas]);

  // Datos para la gráfica circular
  const chartData = [
    { name: 'Efectivo', value: balance.efectivo, color: '#22c55e' },
    { name: 'Bancos', value: balance.bancos, color: '#38bdf8' },
    { name: 'Deuda', value: balance.por_cobrar, color: '#ef4444' }
  ].filter(d => d.value > 0);

  const cardStyle = { 
    background: '#ffffff', 
    padding: '20px', 
    borderRadius: '16px', 
    border: '1px solid #e2e8f0',
    boxShadow: '0 4px 6px -1px rgba(0,0,0,0.05)'
  };

  return (
    <div className="finance-container" style={{ display: 'flex', flexDirection: 'column', gap: '20px', height: 'calc(100vh - 120px)' }}>
      
      {/* --- SECCIÓN DE FILTROS --- */}
      <div style={{ ...cardStyle, display: 'flex', gap: '20px', alignItems: 'flex-end', flexShrink: 0 }}>
        <div style={{ flex: 1 }}>
          <label style={{ fontSize: '11px', fontWeight: '900', color: '#64748b', display:'flex', alignItems:'center', gap:'5px', marginBottom:'8px' }}>
            <User size={14}/> FILTRAR POR CLIENTE
          </label>
          <select 
            value={clienteSel}
            onChange={(e) => setClienteSel(e.target.value)} 
            style={{ width: '100%', padding: '10px', borderRadius: '10px', border: '1px solid #cbd5e1', outline: 'none', fontSize: '14px' }}
          >
            <option value="">Todos los clientes</option>
            {[...new Set(ordenes.map(o => o.cliente))].sort().map(c => <option key={c} value={c}>{c}</option>)}
          </select>
        </div>
        <div style={{ flex: 1 }}>
          <label style={{ fontSize: '11px', fontWeight: '900', color: '#64748b', marginBottom:'8px', display:'block' }}>ESTADO DE CUENTA</label>
          <div style={{ display: 'flex', background: '#f1f5f9', padding: '4px', borderRadius: '12px' }}>
            {["Todos", "Pendiente", "Pagado"].map(f => (
              <button 
                key={f} 
                onClick={() => setFiltroPago(f)} 
                style={{ 
                  flex: 1, padding: '8px', border: 'none', borderRadius: '8px', cursor: 'pointer', transition: '0.2s',
                  background: filtroPago === f ? '#ffffff' : 'transparent',
                  boxShadow: filtroPago === f ? '0 2px 4px rgba(0,0,0,0.1)' : 'none',
                  color: filtroPago === f ? '#0f172a' : '#64748b',
                  fontWeight: filtroPago === f ? 'bold' : 'normal'
                }}
              >
                {f}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* --- RESUMEN DE CAJA DINÁMICO --- */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: '15px', flexShrink: 0 }}>
        <div style={{ ...cardStyle, borderLeft: '4px solid #22c55e' }}>
          <p style={{fontSize:'12px', color:'#64748b', margin:0}}>EFECTIVO</p>
          <h2 style={{margin:'5px 0 0 0', color:'#166534'}}>${balance.efectivo.toFixed(2)}</h2>
        </div>
        <div style={{ ...cardStyle, borderLeft: '4px solid #38bdf8' }}>
          <p style={{fontSize:'12px', color:'#64748b', margin:0}}>BANCOS</p>
          <h2 style={{margin:'5px 0 0 0', color:'#075985'}}>${balance.bancos.toFixed(2)}</h2>
        </div>
        <div style={{ ...cardStyle, borderLeft: '4px solid #ef4444' }}>
          <p style={{fontSize:'12px', color:'#64748b', margin:0}}>POR COBRAR</p>
          <h2 style={{margin:'5px 0 0 0', color:'#991b1b'}}>${balance.por_cobrar.toFixed(2)}</h2>
        </div>
        <div style={{ ...cardStyle, background: '#0f172a', color: 'white' }}>
          <p style={{fontSize:'12px', color:'#94a3b8', margin:0}}>VENTA TOTAL</p>
          <h2 style={{margin:'5px 0 0 0', color:'#38bdf8'}}>${balance.total_ventas.toFixed(2)}</h2>
        </div>
      </div>

      {/* --- TABLA CON SCROLL Y GRÁFICA --- */}
      <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: '20px', flex: 1, minHeight: 0 }}>
        
        {/* TABLA DE ÓRDENES */}
        <div style={{ ...cardStyle, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
          <h3 style={{ fontSize: '16px', marginBottom: '15px', display: 'flex', alignItems: 'center', gap: '10px' }}>
            <Calendar size={18}/> Detalle de Trabajos ({ordenesFiltradas.length})
          </h3>
          <div style={{ overflowY: 'auto', flex: 1, paddingRight: '5px' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}>
              <thead style={{ position: 'sticky', top: 0, background: '#f8fafc', zIndex: 10 }}>
                <tr>
                  <th style={{ textAlign: 'left', padding: '12px', borderBottom: '2px solid #e2e8f0' }}>OT #</th>
                  <th style={{ textAlign: 'left', padding: '12px', borderBottom: '2px solid #e2e8f0' }}>Cliente</th>
                  <th style={{ textAlign: 'left', padding: '12px', borderBottom: '2px solid #e2e8f0' }}>Total</th>
                  <th style={{ textAlign: 'left', padding: '12px', borderBottom: '2px solid #e2e8f0' }}>Saldo</th>
                </tr>
              </thead>
              <tbody>
                {ordenesFiltradas.map(o => (
                  <tr key={o.id} style={{ borderBottom: '1px solid #f1f5f9' }}>
                    <td style={{ padding: '12px', fontWeight: 'bold', color: '#38bdf8' }}>{o.numero_orden}</td>
                    <td style={{ padding: '12px' }}>{o.cliente}</td>
                    <td style={{ padding: '12px' }}>${o.total.toFixed(2)}</td>
                    <td style={{ padding: '12px', color: o.saldo_pendiente > 0 ? '#ef4444' : '#22c55e', fontWeight: 'bold' }}>
                      ${o.saldo_pendiente.toFixed(2)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* GRÁFICA DINÁMICA */}
        <div style={{ ...cardStyle, display: 'flex', flexDirection: 'column' }}>
          <h3 style={{ fontSize: '16px', marginBottom: '15px' }}>Composición de Ingresos</h3>
          <div style={{ flex: 1, width: '100%' }}>
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie 
                  data={chartData} 
                  innerRadius={60} 
                  outerRadius={100} 
                  paddingAngle={5} 
                  dataKey="value"
                >
                  {chartData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
                <Legend verticalAlign="bottom" height={36}/>
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div style={{ marginTop: '20px', padding: '15px', background: '#f8fafc', borderRadius: '12px' }}>
             <p style={{fontSize:'12px', color:'#64748b', margin:'0 0 10px 0'}}>RESUMEN FILTRADO</p>
             <div style={{display:'flex', justifyContent:'space-between', marginBottom:'5px'}}>
                <span style={{fontSize:'14px'}}>Cobrado:</span>
                <span style={{fontWeight:'bold', color:'#16a34a'}}>${(balance.efectivo + balance.bancos).toFixed(2)}</span>
             </div>
             <div style={{display:'flex', justifyContent:'space-between'}}>
                <span style={{fontSize:'14px'}}>Pendiente:</span>
                <span style={{fontWeight:'bold', color:'#dc2626'}}>${balance.por_cobrar.toFixed(2)}</span>
             </div>
          </div>
        </div>

      </div>
    </div>
  );
};

export default FinanceTable;