import os
from dotenv import load_dotenv
from supabase import create_client

# 1. Cargar credenciales del archivo .env
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
BUCKET_NAME = "archivos-erp" # Asegúrate que sea el mismo nombre que en Supabase

# 2. Inicializar cliente
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

def probar_storage():
    nombre_archivo = "test_conexion.txt"
    ruta_en_storage = f"pruebas/{nombre_archivo}"
    
    try:
        print(f"--- Iniciando prueba en bucket: {BUCKET_NAME} ---")

        # Crear un archivo físico temporal para la prueba
        with open(nombre_archivo, "w") as f:
            f.write("Prueba de conexion exitosa para InnovaPixel ERP")

        # 3. Intentar SUBIR el archivo (Prueba de INSERT)
        with open(nombre_archivo, "rb") as f:
            print("Subiendo archivo...")
            supabase.storage.from_(BUCKET_NAME).upload(
                path=ruta_en_storage,
                file=f,
                file_options={"content-type": "text/plain", "upsert": "true"}
            )
        print("✅ ¡SUBIDA EXITOSA!")

        # 4. Intentar OBTENER URL (Prueba de SELECT)
        print("Obteniendo URL pública...")
        url_publica = supabase.storage.from_(BUCKET_NAME).get_public_url(ruta_en_storage)
        print(f"✅ URL generada: {url_publica}")
        
        print("\n--- ¡TODO LISTO! Tus políticas de Supabase funcionan ---")

    except Exception as e:
        print("\n❌ ERROR DETECTADO:")
        print(f"Detalle: {e}")
        print("\nSi el error es 403, revisa que la Policy tenga 'public' y 'anon' activados.")

    finally:
        # Limpieza: borrar el archivo local de prueba
        if os.path.exists(nombre_archivo):
            os.remove(nombre_archivo)

if __name__ == "__main__":
    probar_storage()