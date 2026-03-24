import os
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")

supabase = create_client(url, key)

def probar_conexion():
    try:
        # Intentamos leer la tabla ordenes
        res = supabase.table("ordenes").select("*").limit(1).execute()
        print("✅ ¡CONEXIÓN EXITOSA!")
        print(f"Datos recibidos: {res.data}")
    except Exception as e:
        print("❌ ERROR DE CONEXIÓN:")
        print(e)

if __name__ == "__main__":
    probar_conexion()