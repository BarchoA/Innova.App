import React, { useState } from 'react';
import { 
  X, User, Phone, AlignLeft, Lock, ShieldCheck, 
  ArrowRight, Eye, EyeOff 
} from 'lucide-react';
import { colors } from '../constants/colors.js';

const modalStyles = {
  overlay: {
    position: 'fixed',
    top: 0, left: 0, right: 0, bottom: 0,
    backgroundColor: 'rgba(0,0,0,0.85)',
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    zIndex: 9999,
    backdropFilter: 'blur(8px)'
  },
  content: {
    background: '#111827',
    width: '400px',
    padding: '30px',
    borderRadius: '16px',
    border: `1px solid ${colors.border || '#334155'}`,
    boxShadow: '0 20px 25px -5px rgba(0, 0, 0, 0.5)',
    display: 'flex',
    flexDirection: 'column',
    gap: '15px'
  },
  inputGroup: {
    display: 'flex',
    alignItems: 'center',
    gap: '10px',
    background: 'rgba(255,255,255,0.05)',
    padding: '10px 15px',
    borderRadius: '10px',
    border: `1px solid ${colors.border || '#334155'}`
  },
  input: {
    background: 'transparent',
    border: 'none',
    color: 'white',
    width: '100%',
    outline: 'none',
    fontSize: '14px'
  }
};

// --- MODAL DE AUTENTICACIÓN ADMIN (CORREGIDO) ---
export const AuthModal = ({ isOpen, onClose, onSuccess }) => {
  const [passInput, setPassInput] = useState("");
  const [showPass, setShowPass] = useState(false);

  if (!isOpen) return null;

  const handleSubmit = (e) => {
    if (e) e.preventDefault();
    // Validación de la clave maestra
    if (passInput === '1234') { 
      onSuccess(); // Esto cambia el rol a admin en App.jsx
      setPassInput("");
    } else {
      alert("Contraseña incorrecta");
      setPassInput("");
    }
  };

  return (
    <div style={{
      position: 'fixed', top: 0, left: 0, right: 0, bottom: 0,
      backgroundColor: 'rgba(2, 6, 23, 0.85)',
      backdropFilter: 'blur(12px)',
      display: 'flex', justifyContent: 'center', alignItems: 'center',
      zIndex: 10000,
      padding: '20px'
    }}>
      <div style={{
        background: 'linear-gradient(145deg, #1e293b, #0f172a)',
        width: '100%', maxWidth: '380px',
        padding: '40px 30px',
        borderRadius: '24px',
        border: `1px solid rgba(34, 211, 238, 0.3)`,
        boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.5)',
        textAlign: 'center'
      }}>
        <div style={{
          width: '64px', height: '64px',
          background: 'rgba(34, 211, 238, 0.1)',
          borderRadius: '20px',
          display: 'flex', justifyContent: 'center', alignItems: 'center',
          margin: '0 auto 24px auto',
          color: colors.pixel || '#22d3ee',
          border: `1px solid rgba(34, 211, 238, 0.3)`
        }}>
          <ShieldCheck size={32} />
        </div>

        <h2 style={{ color: 'white', fontSize: '24px', fontWeight: 'bold', marginBottom: '8px' }}>
          Panel Admin
        </h2>
        <p style={{ color: colors.muted || '#94a3b8', fontSize: '14px', marginBottom: '32px' }}>
          Ingresa la contraseña maestra para InnovaPixel.
        </p>

        <form onSubmit={handleSubmit}>
          <div style={{ position: 'relative', marginBottom: '24px' }}>
            <div style={{ position: 'absolute', left: '16px', top: '50%', transform: 'translateY(-50%)', color: '#64748b' }}>
              <Lock size={18} />
            </div>
            
            <input
              type={showPass ? "text" : "password"}
              value={passInput}
              onChange={(e) => setPassInput(e.target.value)}
              placeholder="Contraseña"
              autoFocus
              style={{
                width: '100%',
                background: 'rgba(15, 23, 42, 0.6)',
                border: `1px solid rgba(255, 255, 255, 0.1)`,
                borderRadius: '14px',
                padding: '14px 45px',
                color: 'white',
                fontSize: '16px',
                outline: 'none',
                boxSizing: 'border-box'
              }}
            />

            <button
              type="button"
              onClick={() => setShowPass(!showPass)}
              style={{
                position: 'absolute', right: '16px', top: '50%',
                transform: 'translateY(-50%)', background: 'none',
                border: 'none', color: '#64748b', cursor: 'pointer'
              }}
            >
              {showPass ? <EyeOff size={18} /> : <Eye size={18} />}
            </button>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <button
              type="submit"
              style={{
                width: '100%',
                background: colors.pixel || '#22d3ee',
                color: '#0f172a',
                border: 'none',
                padding: '14px',
                borderRadius: '14px',
                fontWeight: 'bold',
                fontSize: '16px',
                cursor: 'pointer',
                display: 'flex',
                justifyContent: 'center',
                alignItems: 'center',
                gap: '8px'
              }}
            >
              Acceder <ArrowRight size={18} />
            </button>
            
            <button
              type="button"
              onClick={onClose}
              style={{ background: 'transparent', color: '#64748b', border: 'none', cursor: 'pointer', fontSize: '14px' }}
            >
              Cancelar
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};