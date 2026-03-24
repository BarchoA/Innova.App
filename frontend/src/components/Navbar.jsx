import React from 'react';
import { 
  LayoutDashboard, BadgeDollarSign, Search, ShieldCheck, 
  User, Plus, Eye 
} from 'lucide-react'; 
import { styles } from '../styles/componentStyles.js';
import { colors } from '../constants/colors.js';

const Navbar = ({ 
  rol, setRol, tab, setTab, setBusqueda, setPaginaActual, 
  intentarAccesoAdmin, abrirFormularioNuevaOrden 
}) => {
  return (
    <div style={{ position: 'sticky', top: 0, zIndex: 1000, background: colors.background }}>
      {/* Selector de Roles con texto en Negro */}
      <div style={{display:'flex', justifyContent:'flex-end', gap:'10px', padding: '5px 20px', marginBottom:'-5px'}}>
         <button 
           onClick={intentarAccesoAdmin} 
           style={rol==='admin' ? 
            {...styles.btnAct, background:colors.success, color: 'black', fontWeight: 'bold', padding:'4px 10px'} : 
            {...styles.btnAct, background:colors.card, color:colors.muted, padding:'4px 10px'}}
         >
           <ShieldCheck size={14} color="black"/> Admin
         </button>
         <button 
           onClick={()=>setRol('produccion')} 
           style={rol==='produccion' ? 
            {...styles.btnAct, background:colors.innova, color: 'black', fontWeight: 'bold', padding:'4px 10px'} : 
            {...styles.btnAct, background:colors.card, color:colors.muted, padding:'4px 10px'}}
         >
           <User size={14} color="black"/> Producción
         </button>
         <button 
           onClick={()=>setRol('lector')} 
           style={rol==='lector' ? 
            {...styles.btnAct, background:'#ccc', color: 'black', fontWeight: 'bold', padding:'4px 10px'} : 
            {...styles.btnAct, background:colors.card, color:colors.muted, padding:'4px 10px'}}
         >
           <Eye size={14} color="black"/> Lector
         </button>
      </div>

      <nav style={{...styles.navbar, gap: '20px'}}>
        <div style={{display: 'flex', alignItems: 'center', gap: '30px'}}>
          <div style={styles.logo}>Innova<span>Pixel</span></div>
          
          {/* Botón Nueva Orden - Solo visible para Admin */}
          {rol === 'admin' && (
            <button 
              onClick={() => abrirFormularioNuevaOrden()} 
              style={{
                background: colors.success, 
                color: 'white', 
                border: 'none', 
                padding: '10px 18px', 
                borderRadius: '8px', 
                fontWeight: 'bold', 
                display: 'flex', 
                alignItems: 'center', 
                gap: '8px',
                cursor: 'pointer'
              }}
            >
              <Plus size={18} /> NUEVA ORDEN
            </button>
          )}
        </div>
        
        <div style={styles.menu}>
          {/* LOCAL ahora es ORDENES */}
          <button 
            onClick={() => {setTab('produccion'); setPaginaActual(1);}} 
            style={tab === 'produccion' ? styles.menuActive : styles.menuBtn}
          >
            <LayoutDashboard size={18}/> ORDENES
          </button>

          {/* CAJA ahora es FINANZAS (Solo Admin) */}
          {rol === 'admin' && (
            <button 
              onClick={() => {setTab('finanzas'); setPaginaActual(1);}} 
              style={tab === 'finanzas' ? styles.menuActive : styles.menuBtn}
            >
              <BadgeDollarSign size={18}/> FINANZAS
            </button>
          )}
        </div>

        <div style={styles.searchBox}>
          <Search size={16} color={colors.muted} />
          <input 
            placeholder="Buscar cliente u orden..." 
            onChange={e => {setBusqueda(e.target.value); setPaginaActual(1);}} 
            style={styles.searchInput}
          />
        </div>
      </nav>
    </div>
  );
};

export default Navbar;