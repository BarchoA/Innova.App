import React from 'react';
import { Wallet, Landmark, ReceiptText } from 'lucide-react';
import { styles } from '../styles/componentStyles.js';
import { colors } from '../constants/colors.js';

const StatsCards = ({ balance }) => {
  return (
    <div style={styles.gridCards}>
      <div style={{...styles.cardDash, borderTop:`4px solid ${colors.success}`}}><Wallet color={colors.success}/><small>Efectivo</small><h2>${balance.efectivo.toFixed(2)}</h2></div>
      <div style={{...styles.cardDash, borderTop:`4px solid ${colors.innova}`}}><Landmark color={colors.innova}/><small>Bancos</small><h2>${balance.bancos.toFixed(2)}</h2></div>
      <div style={{...styles.cardDash, borderTop:`4px solid ${colors.danger}`}}><ReceiptText color={colors.danger}/><small>Por Cobrar</small><h2 style={{color:colors.danger}}>${balance.por_cobrar.toFixed(2)}</h2></div>
    </div>
  );
};
export default StatsCards;