import { colors } from '../constants/colors.js';

export const injectGlobalStyles = () => {
  const styleTag = document.createElement("style");
  styleTag.innerHTML = `
    * { box-sizing: border-box; transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1); }
    body, html { margin: 0; padding: 0; background-color: ${colors.bg}; width: 100%; min-height: 100vh; font-family: 'Segoe UI', sans-serif; color: white; }
    .app-viewport { width: 100%; padding: 20px; display: flex; flex-direction: column; align-items: center; }
    .main-content-wrapper { width: 100%; max-width: 1600px; display: flex; flex-direction: column; gap: 20px; }
    .modal-overlay { position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.85); display: flex; align-items: center; justify-content: center; z-index: 1000; padding: 20px; }
    ::-webkit-scrollbar { height: 8px; }
    ::-webkit-scrollbar-thumb { background: ${colors.border}; borderRadius: 10px; }
  `;
  document.head.appendChild(styleTag);
};