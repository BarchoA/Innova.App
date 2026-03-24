// src/styles/componentStyles.js

export const styles = {
  // Barra de navegación superior
  navbar: {
    height: '70px',
    backgroundColor: '#ffffff',
    borderBottom: '1px solid #e2e8f0',
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: '0 25px',
    boxShadow: '0 2px 4px rgba(0,0,0,0.02)',
    zIndex: 10
  },

  // Logotipo de InnovaPixel
  logo: {
    fontSize: '20px',
    fontWeight: '900',
    color: '#0f172a',
    letterSpacing: '-1px',
    cursor: 'default'
  },

  // Contenedor de búsqueda
  searchBox: {
    display: 'flex',
    alignItems: 'center',
    gap: '10px',
    backgroundColor: '#f1f5f9',
    padding: '8px 15px',
    borderRadius: '10px',
    border: '1px solid #e2e8f0',
    width: '320px',
    transition: 'border-color 0.2s'
  },

  searchInput: {
    backgroundColor: 'transparent',
    border: 'none',
    color: '#1e293b',
    outline: 'none',
    fontSize: '13px',
    width: '100%',
    fontWeight: '500'
  },

  // Botón "NUEVA ORDEN"
  menuActive: {
    backgroundColor: '#38bdf8', // Cyan InnovaPixel
    color: '#ffffff',
    border: 'none',
    padding: '10px 18px',
    borderRadius: '10px',
    cursor: 'pointer',
    fontSize: '13px',
    fontWeight: '800',
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    boxShadow: '0 4px 6px -1px rgba(56, 189, 248, 0.2)'
  },

  iconCircle: {
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: '50%',
    backgroundColor: 'rgba(255, 255, 255, 0.2)',
    padding: '4px'
  },

  // Selectores de Tab (Local / Redes / Caja)
  tabPills: {
    display: 'flex',
    backgroundColor: '#f1f5f9',
    padding: '4px',
    borderRadius: '10px',
    border: '1px solid #e2e8f0',
    gap: '4px'
  },

  // Botones de Rol (Diseño / Admin)
  roleBtn: {
    backgroundColor: '#ffffff',
    border: '1px solid #e2e8f0',
    color: '#64748b',
    padding: '8px 14px',
    borderRadius: '10px',
    cursor: 'pointer',
    fontSize: '12px',
    fontWeight: '700',
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    transition: 'all 0.2s'
  },

  // Botones de la tarjeta (Efe, Tra, Mod, Anular)
  btnPay: {
    backgroundColor: '#ffffff',
    border: '1px solid #e2e8f0',
    color: '#475569',
    padding: '8px 4px',
    borderRadius: '8px',
    fontSize: '10px',
    fontWeight: '800',
    cursor: 'pointer',
    display: 'flex',
    flexDirection: 'column',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '4px',
    transition: 'all 0.2s'
  },

  // Inputs del Formulario Moderno
  formInput: {
    backgroundColor: '#ffffff',
    border: '1px solid #cbd5e1',
    color: '#1e293b',
    padding: '12px',
    borderRadius: '10px',
    width: '100%',
    fontSize: '14px',
    outline: 'none',
    boxSizing: 'border-box',
    transition: 'border-color 0.2s'
  }
};