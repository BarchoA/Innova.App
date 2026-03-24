import os
import uuid
from typing import List, Optional
from datetime import datetime
from fastapi import FastAPI, HTTPException, UploadFile, File, Response, Form, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from fpdf import FPDF
from dotenv import load_dotenv
from supabase import create_client, Client

# --- CONFIGURACIÓN ---
load_dotenv()

# Opción A: Si usas archivo .env (Recomendado para Git)
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

# Opción B: Forzar los valores (Si no quieres usar .env por ahora)
if not SUPABASE_URL:
    SUPABASE_URL = "https://xqczpicbajluyczswxvw.supabase.co"
if not SUPABASE_KEY:
    SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6InhxY3pwaWNiYWpsdXljenN3eHZ3Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NzM3OTcwMDQsImV4cCI6MjA4OTM3MzAwNH0.53zHiCePg4wLEcO-Rhxqst239NAIUbW7qgP_r2yhmpc"

BUCKET_NAME = "archivos-erp"

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Faltan credenciales SUPABASE_URL y SUPABASE_KEY en el archivo .env")

# Conexión única a Supabase
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

app = FastAPI(title="InnovaPixel ERP Cloud")

# Middleware para permitir conexión desde cualquier computadora
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- SCHEMAS (Pydantic) ---
class LoginRequest(BaseModel):
    username: str
    password: str

class PagoUpdate(BaseModel): 
    metodo: str

class EstadoUpdate(BaseModel):
    nuevo_estado: str

class BulkRedes(BaseModel):
    ordenes: List[dict]

class OrdenUpdate(BaseModel):
    cliente: str
    telefono: str
    descripcion: str
    total: float
    abono_efectivo: float
    abono_transferencia: float
# En main.py busca esto:

class OrdenCreate(BaseModel):
    cliente: str
    telefono: str
    descripcion: str
    total: float = 0.0
    abono_efectivo: float = 0.0
    abono_transferencia: float = 0.0
    es_online: bool = False
    servicio: str = "General"  # <--- Agrega el = "General"
    necesita_envio: bool = False
    ciudad: str = ""           # <--- Agrega el = ""

USER_DB = {"admin": "admin123", "prod": "prod123", "lector": "read123"}

# --- ENDPOINTS DE SESIÓN ---

@app.post("/login")
def login(data: LoginRequest):
    if data.username in USER_DB and USER_DB[data.username] == data.password:
        return {"role": data.username}
    raise HTTPException(status_code=401, detail="Credenciales incorrectas")

# --- ENDPOINTS DE ÓRDENES ---

@app.get("/ordenes")
def listar_ordenes():
    try:
        # Consulta con relación 'archivos' incluida
        res = supabase.table("ordenes").select("*, archivos(*)").order("numero_orden", desc=True).execute()
        
        # Mapeo para que el Frontend reciba la estructura exacta que ya usa
        for o in res.data:
            o["archivos"] = [{
                "id": a["id"],
                "nombre": a["nombre_original"],
                "url": a["nombre_servidor"], # Contiene la URL pública de Supabase
                "tipo": a["tipo_categoria"]
            } for a in o.get("archivos", [])]
        return res.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ordenes")
def crear_orden(o: dict):
    try:
        total = float(o.get("total") or 0)
        efe = float(o.get("abono_efectivo") or 0)
        tra = float(o.get("abono_transferencia") or 0)
        
        nueva_data = {
            "cliente": o.get("cliente"),
            "telefono": o.get("telefono"),
            "descripcion": o.get("descripcion"),
            "total": total,
            "abono_efectivo": efe,
            "abono_transferencia": tra,
            "saldo_pendiente": round(total - (efe + tra), 2),
            "estado": "Aprobación",
            "es_online": bool(o.get("es_online", False)),
            "necesita_envio": bool(o.get("necesita_envio", False)),
            "ciudad": o.get("ciudad", ""),
            "servicio": o.get("servicio", ""),
            "notas": o.get("notas", "")
        }
        res = supabase.table("ordenes").insert(nueva_data).execute()
        return {"status": "ok", "id": res.data[0]["id"], "numero_orden": res.data[0]["numero_orden"]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/ordenes/{orden_id}/update_data")
def actualizar_datos(orden_id: str, data: OrdenUpdate):
    try:
        saldo = round(data.total - (data.abono_efectivo + data.abono_transferencia), 2)
        update_dict = {
            "cliente": data.cliente,
            "telefono": data.telefono,
            "descripcion": data.descripcion,
            "total": data.total,
            "abono_efectivo": data.abono_efectivo,
            "abono_transferencia": data.abono_transferencia,
            "saldo_pendiente": saldo
        }
        supabase.table("ordenes").update(update_dict).eq("id", orden_id).execute()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/ordenes/{orden_id}/update_status")
def actualizar_estado_orden(orden_id: str, data: EstadoUpdate):
    try:
        supabase.table("ordenes").update({"estado": data.nuevo_estado}).eq("id", orden_id).execute()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/ordenes/{id}/pagar_saldo")
async def pagar_saldo_rapido(id: str, data: dict):
    try:
        metodo = data.get("metodo") # 'efectivo' o 'transferencia'
        
        # 1. Obtener la orden de Supabase
        res = supabase.table("ordenes").select("*").eq("id", id).single().execute()
        o = res.data
        if not o:
            raise HTTPException(status_code=404, detail="Orden no encontrada")

        # 2. Convertir a float tratando Nones como 0
        saldo = float(o.get('saldo_pendiente') or 0)
        efe_actual = float(o.get('abono_efectivo') or 0)
        tra_actual = float(o.get('abono_transferencia') or 0)

        if saldo <= 0:
            return {"message": "Sin saldo pendiente"}

        # 3. Preparar la actualización
        updates = {"saldo_pendiente": 0}

        if metodo == 'efectivo':
            updates["abono_efectivo"] = efe_actual + saldo
        else:
            updates["abono_transferencia"] = tra_actual + saldo

        # 4. Guardar en Supabase
        supabase.table("ordenes").update(updates).eq("id", id).execute()
        
        return {"status": "success"}

    except Exception as e:
        print(f"Error en Pago: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

# --- GESTIÓN DE ARCHIVOS CLOUD ---

@app.post("/ordenes/{orden_id}/upload")
async def subir_archivos(orden_id: str, tipo: str = Form(...), files: List[UploadFile] = File(...)):
    try:
        for file in files:
            file_ext = file.filename.split(".")[-1]
            # Generamos un path único dentro del bucket
            file_path = f"{orden_id}/{uuid.uuid4()}.{file_ext}"
            content = await file.read()
            
            # 1. Subir al Storage de Supabase
            supabase.storage.from_(BUCKET_NAME).upload(
                path=file_path,
                file=content,
                file_options={"content-type": file.content_type}
            )
            
            # 2. Obtener la URL Pública permanente
            url_res = supabase.storage.from_(BUCKET_NAME).get_public_url(file_path)
            
            # 3. Registrar en la tabla 'archivos'
            archivo_data = {
                "orden_id": orden_id,
                "nombre_original": file.filename,
                "nombre_servidor": url_res, # Guardamos la URL completa para el frontend
                "tipo_categoria": tipo
            }
            supabase.table("archivos").insert(archivo_data).execute()

        return {"status": "ok"}
    except Exception as e:
        print(f"Error en upload: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/ordenes/{id}")
async def eliminar_orden(id: str):
    try:
        # 1. Borrar de la tabla ordenes
        res = supabase.table("ordenes").delete().eq("id", id).execute()
        
        # Opcional: Podrías borrar también los archivos asociados en el Storage aquí
        
        return {"status": "success", "message": "Orden eliminada"}
    except Exception as e:
        print(f"Error al eliminar: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# --- GENERACIÓN DE PDF (DISEÑO INNOVAPIXEL) ---

@app.get("/ordenes/{id}/pdf")
def generar_comprobante_pdf(id: str):
    try:
        # 1. Traer datos de Supabase
        res = supabase.table("ordenes").select("*").eq("id", id).single().execute()
        o = res.data
        if not o:
            raise HTTPException(status_code=404, detail="Orden no encontrada")

        # 2. Configurar PDF con soporte para caracteres básicos
        pdf = FPDF()
        pdf.add_page()
        
        # --- FUNCIÓN CRÍTICA PARA EVITAR EL ERROR 500 ---
        def safe_str(text):
            if text is None: return ""
            # Reemplaza tildes y caracteres que FPDF 'Arial' no entiende por defecto
            replacements = {
                'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u',
                'Á': 'A', 'É': 'E', 'Í': 'I', 'Ó': 'O', 'Ú': 'U',
                'ñ': 'n', 'Ñ': 'N'
            }
            txt = str(text)
            for key, val in replacements.items():
                txt = txt.replace(key, val)
            return txt.encode('latin-1', 'replace').decode('latin-1')

        # --- DISEÑO DEL PDF ---
        # Encabezado InnovaPixel
        pdf.set_fill_color(56, 189, 248) 
        pdf.rect(0, 0, 210, 35, 'F')
        
        pdf.set_font("Arial", 'B', 22)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 15, "INNOVAPIXEL ECUADOR", ln=True, align='C')
        
        pdf.set_font("Arial", '', 12)
        pdf.cell(0, 5, safe_str(f"Orden de Trabajo # {o.get('numero_orden', 'S/N')}"), ln=True, align='C')
        pdf.ln(20)
        
        # Datos del Cliente
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(40, 10, "CLIENTE:", 0)
        pdf.set_font("Arial", '', 11)
        pdf.cell(0, 10, safe_str(o.get('cliente', 'S/N')).upper(), ln=True)
        
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(40, 10, "DESCRIPCION:", 0)
        pdf.set_font("Arial", '', 11)
        pdf.multi_cell(0, 8, safe_str(o.get('descripcion', 'Sin descripcion')))
        
        pdf.ln(10)
        
        # Tabla de Valores (Aseguramos que sean números)
        total = float(o.get('total', 0) or 0)
        saldo = float(o.get('saldo_pendiente', 0) or 0)

        pdf.set_font("Arial", 'B', 11)
        pdf.cell(100, 10, "VALOR TOTAL:", 1)
        pdf.cell(0, 10, f"$ {total:.2f}", 1, ln=True, align='R')
        
        pdf.cell(100, 10, "SALDO PENDIENTE:", 1)
        pdf.set_text_color(239, 68, 68) 
        pdf.cell(0, 10, f"$ {saldo:.2f}", 1, ln=True, align='R')
        
        # 3. Generar salida binaria
        # Importante: dest='S' devuelve un string en FPDF, lo pasamos a bytes
        pdf_content = pdf.output(dest='S').encode('latin-1')
        
        return Response(
            content=pdf_content,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=OT_{o.get('numero_orden', '0')}.pdf",
                "Access-Control-Expose-Headers": "Content-Disposition"
            }
        )

    except Exception as e:
        # Imprime el error real en tu terminal de Python para que lo veas
        print(f"--- ERROR CRÍTICO PDF ---")
        print(str(e))
        raise HTTPException(status_code=500, detail=f"Error interno: {str(e)}")

# --- IMPORTACIÓN MASIVA ---

@app.post("/redes/bulk")
def importar_bulk(data: BulkRedes):
    try:
        for o in data.ordenes:
            total = float(o.get("total", 0))
            nueva_orden = {
                "cliente": o.get("cliente"),
                "telefono": o.get("telefono", ""),
                "descripcion": o.get("descripcion", "Importado de Redes"),
                "total": total,
                "saldo_pendiente": total,
                "estado": "Aprobación",
                "es_online": True
            }
            supabase.table("ordenes").insert(nueva_orden).execute()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # Corriendo en el puerto 3000
    uvicorn.run(app, host="0.0.0.0", port=3000)