import os
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, HTTPException, UploadFile, File, Response, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from fpdf import FPDF
from dotenv import load_dotenv
from supabase import create_client, Client
import uuid # Para generar nombres únicos para los archivos

# --- CARGAR CONFIGURACIÓN ---
load_dotenv()
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise ValueError("Error: Faltan SUPABASE_URL y SUPABASE_KEY en las variables de entorno.")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

USER_DB = {"admin": "admin123", "prod": "prod123", "lector": "read123"}

app = FastAPI(title="InnovaPixel ERP v2")

# --- MIDDLEWARE CORS ---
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

class OrdenUpdate(BaseModel):
    cliente: str
    telefono: str
    descripcion: str
    total: float
    abono_efectivo: float
    abono_transferencia: float
    servicio: Optional[str] = ""
    necesita_envio: Optional[bool] = False
    ciudad: Optional[str] = ""

class BulkRedes(BaseModel):
    ordenes: List[dict]

# --- ENDPOINTS ---

@app.post("/login")
def login(data: LoginRequest):
    if data.username in USER_DB and USER_DB[data.username] == data.password:
        return {"role": data.username}
    raise HTTPException(status_code=401, detail="Credenciales incorrectas")

@app.get("/ordenes")
def listar_ordenes():
    try:
        # Trae órdenes con sus archivos relacionados mediante la relación en Supabase
        response = supabase.table("ordenes").select("*, archivos(*)").order("num_orden", desc=True).execute()
        return response.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/ordenes")
def crear_orden(o: dict):
    try:
        # 1. Cambiamos 'numero_orden' por 'num_orden' para que coincida con el nuevo SQL
        res_max = supabase.table("ordenes").select("num_orden").order("num_orden", desc=True).limit(1).execute()
        
        # Si no hay registros, empezamos en 1000
        max_num = res_max.data[0]['num_orden'] if res_max.data else 1000
        
        total = float(o.get("total") or 0)
        efe = float(o.get("abono_efectivo") or 0)
        tra = float(o.get("abono_transferencia") or 0)
        
        nueva_orden = {
            "num_orden": int(max_num) + 1,
            "cliente": o.get("cliente"),
            "telefono": o.get("telefono"),
            "descripcion": o.get("descripcion"),
            "total": total,
            "abono_efectivo": efe,
            "abono_transferencia": tra,
            "saldo_pendiente": round(total - (efe + tra), 2),
            "estado": o.get("estado", "Aprobación"),
            "es_online": bool(o.get("es_online", False)),
            "necesita_envio": bool(o.get("necesita_envio", False)),
            "ciudad": o.get("ciudad", ""),
            "servicio": o.get("servicio", ""),
            "prioridad": o.get("prioridad", "normal"),
            "notas": o.get("notas", "")
        }
        
        # 2. Insertar en la tabla 'ordenes'
        res = supabase.table("ordenes").insert(nueva_orden).execute()
        
        # 3. Retornar la respuesta con los nombres correctos
        return {
            "status": "ok", 
            "id": res.data[0]['id'], 
            "num_orden": res.data[0]['num_orden']
        }
    except Exception as e:
        # Este print te ayudará a ver el error real en la terminal de VS Code
        print(f"Error detectado: {e}")
        raise HTTPException(status_code=400, detail=str(e))
@app.post("/upload")
async def upload_file(orden_id: str = Form(...), file: UploadFile = File(...)):
    try:
        # 1. Crear un nombre único para el archivo (evita que se sobrescriban)
        file_extension = file.filename.split(".")[-1]
        file_name = f"{uuid.uuid4()}.{file_extension}"
        
        # 2. Leer el contenido del archivo
        file_content = await file.read()
        
        # 3. Subir el archivo al bucket "archivos_ordenes" que creamos antes
        # Asegúrate de que el nombre del bucket sea EXACTAMENTE "archivos_ordenes"
        path_in_bucket = f"{orden_id}/{file_name}"
        res_storage = supabase.storage.from_("archivos_ordenes").upload(
            path=path_in_bucket,
            file=file_content,
            file_options={"content-type": file.content_type}
        )
        
        # 4. Obtener la URL pública del archivo
        url_archivo = supabase.storage.from_("archivos_ordenes").get_public_url(path_in_bucket)
        
        # 5. Guardar la referencia en la tabla "archivos" de la base de datos
        datos_archivo = {
            "orden_id": orden_id,
            "nombre_archivo": file.filename,
            "url_archivo": url_archivo,
            "tipo_archivo": file.content_type
        }
        
        res_db = supabase.table("archivos").insert(datos_archivo).execute()
        
        return {
            "status": "ok",
            "mensaje": "Archivo subido correctamente",
            "url": url_archivo,
            "db_id": res_db.data[0]['id']
        }
        
    except Exception as e:
        print(f"Error al subir: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    
@app.post("/ordenes/{orden_id}/upload")
async def subir_archivos(orden_id: str, tipo: str = Form(...), files: List[UploadFile] = File(...)):
    try:
        for file in files:
            file_content = await file.read()
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            # Ruta física en el bucket: carpeta orden_id / nombre_archivo
            storage_path = f"{orden_id}/{tipo}_{timestamp}_{file.filename}"
            
            # 1. Subir al Storage Bucket 'archivos-erp'
            supabase.storage.from_("archivos-erp").upload(storage_path, file_content)
            
            # 2. Obtener la URL pública
            public_url = supabase.storage.from_("archivos-erp").get_public_url(storage_path)
            
            # 3. Guardar registro en la tabla 'archivos'
            nuevo_adjunto = {
                "orden_id": orden_id,
                "nombre_original": file.filename,
                "url": public_url,
                "tipo_categoria": tipo,
                "storage_path": storage_path
            }
            supabase.table("archivos").insert(nuevo_adjunto).execute()
            
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/archivos/{archivo_id}")
async def eliminar_archivo(archivo_id: str):
    try:
        # Obtener la ruta del storage antes de borrar el registro
        res = supabase.table("archivos").select("storage_path").eq("id", archivo_id).single().execute()
        if res.data:
            path = res.data['storage_path']
            # Borrar del Storage
            supabase.storage.from_("archivos-erp").remove([path])
            # Borrar de la tabla
            supabase.table("archivos").delete().eq("id", archivo_id).execute()
            return {"status": "success"}
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/ordenes/{orden_id}/update_status")
def actualizar_estado(orden_id: str, data: EstadoUpdate):
    try:
        supabase.table("ordenes").update({"estado": data.nuevo_estado}).eq("id", orden_id).execute()
        return {"status": "ok"}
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
            "saldo_pendiente": saldo,
            "servicio": data.servicio, 
            "necesita_envio": data.necesita_envio, 
            "ciudad": data.ciudad
        }
        supabase.table("ordenes").update(update_dict).eq("id", orden_id).execute()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.put("/ordenes/{orden_id}/pagar_saldo")
def liquidar_pago(orden_id: str, data: PagoUpdate):
    try:
        res = supabase.table("ordenes").select("*").eq("id", orden_id).single().execute()
        o = res.data
        if data.metodo == "efectivo":
            nuevo_efe = float(o['abono_efectivo']) + float(o['saldo_pendiente'])
            supabase.table("ordenes").update({"abono_efectivo": nuevo_efe, "saldo_pendiente": 0}).eq("id", orden_id).execute()
        else:
            nuevo_tra = float(o['abono_transferencia']) + float(o['saldo_pendiente'])
            supabase.table("ordenes").update({"abono_transferencia": nuevo_tra, "saldo_pendiente": 0}).eq("id", orden_id).execute()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/ordenes/{orden_id}/pdf")
def generar_comprobante_pdf(orden_id: str):
    try:
        res = supabase.table("ordenes").select("*").eq("id", orden_id).single().execute()
        orden = res.data
        
        pdf = FPDF()
        pdf.add_page()
        # Cabecera
        pdf.set_fill_color(56, 189, 248) 
        pdf.rect(0, 0, 210, 35, 'F')
        pdf.set_font("Arial", 'B', 22)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 15, "INNOVAPIXEL ECUADOR", ln=True, align='C')
        pdf.set_font("Arial", '', 12)
        pdf.cell(0, 5, f"Orden de Trabajo # {orden['num_orden']}", ln=True, align='C')
        pdf.ln(20)
        
        # Datos
        pdf.set_text_color(0, 0, 0)
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(40, 10, "CLIENTE:", 0)
        pdf.set_font("Arial", '', 11)
        pdf.cell(0, 10, str(orden['cliente']).upper(), ln=True)
        
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(40, 10, "DESCRIPCION:", 0)
        pdf.set_font("Arial", '', 11)
        pdf.multi_cell(0, 8, str(orden['descripcion']))
        
        pdf.ln(10)
        pdf.set_font("Arial", 'B', 11)
        pdf.cell(100, 10, "VALOR TOTAL:", 1)
        pdf.cell(0, 10, f"$ {float(orden['total']):.2f}", 1, ln=True, align='R')
        pdf.cell(100, 10, "SALDO PENDIENTE:", 1)
        pdf.set_text_color(239, 68, 68)
        pdf.cell(0, 10, f"$ {float(orden['saldo_pendiente']):.2f}", 1, ln=True, align='R')
        
        # Salida a memoria
        pdf_content = pdf.output(dest='S').encode('latin-1')
        return Response(
            content=pdf_content, 
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=OT_{orden['num_orden']}.pdf"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/redes/bulk")
def importar_bulk(data: BulkRedes):
    try:
        # Buscamos el último número para la secuencia
        res_max = supabase.table("ordenes").select("num_orden").order("num_orden", desc=True).limit(1).execute()
        max_num = res_max.data[0]['num_orden'] if res_max.data else 1000
        
        nuevas_ordenes = []
        for i, o in enumerate(data.ordenes):
            total = float(o.get("total", 0))
            nuevas_ordenes.append({
                "num_orden": max_num + (i + 1),
                "cliente": o.get("cliente"),
                "telefono": o.get("telefono", ""),
                "descripcion": o.get("descripcion", "Importado de Redes"),
                "total": total,
                "saldo_pendiente": total,
                "estado": "Aprobación",
                "es_online": True
            })
        
        if nuevas_ordenes:
            supabase.table("ordenes").insert(nuevas_ordenes).execute()
            
        return {"status": "ok", "procesados": len(nuevas_ordenes)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.delete("/ordenes/{orden_id}")
def eliminar_orden(orden_id: str):
    try:
        # 1. Obtener y borrar archivos asociados del Storage
        res_archivos = supabase.table("archivos").select("storage_path").eq("orden_id", orden_id).execute()
        paths = [a['storage_path'] for a in res_archivos.data if a.get('storage_path')]
        if paths:
            supabase.storage.from_("archivos-erp").remove(paths)
            
        # 2. Borrar la orden (si configuraste ON DELETE CASCADE en la DB, los archivos se borran solos)
        supabase.table("ordenes").delete().eq("id", orden_id).execute()
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    # Puerto dinámico para Render o puerto 3000 local
    port = int(os.environ.get("PORT", 3000))
    uvicorn.run(app, host="0.0.0.0", port=port)