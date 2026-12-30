#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Sistema automatizado para consulta de papeletas en Callao (pagopapeletascallao.pe)
Desarrollado con Python, Playwright y el navegador antidetect Camoufox.
Resolución de CAPTCHA 100% local mediante EasyOCR con filtro de color y perfil persistente.
"""

import os
import sys
import re
import time
import base64
import argparse
from datetime import datetime
from pathlib import Path
import numpy as np
import cv2
from PIL import Image
from camoufox.sync_api import Camoufox

# Inicializador global para el lector de EasyOCR (se carga una sola vez en memoria)
_EASYOCR_READER = None


def obtener_reader_easyocr():
    """Inicializa y reutiliza la instancia local de EasyOCR."""
    global _EASYOCR_READER
    if _EASYOCR_READER is None:
        import easyocr
        print("[*] Inicializando modelo local de EasyOCR...")
        _EASYOCR_READER = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _EASYOCR_READER


def pausar(segundos: float, descripcion: str = ""):
    """Aplica una pausa controlada con mensaje descriptivo para una navegación humanizada."""
    if descripcion:
        print(f"    [Pausa {segundos}s] {descripcion}...")
    time.sleep(segundos)


def guardar_imagen_captcha(page, selector: str, carpeta_destino: str, placa: str) -> str:
    """
    Descarga la imagen del CAPTCHA del portal de Callao y la almacena en captchas/.
    Si el atributo src contiene datos en Base64, los decodifica directamente a PNG sin pérdida.
    De lo contrario, captura el elemento renderizado mediante screenshot.
    """
    os.makedirs(carpeta_destino, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_archivo = f"captcha_{placa}_{timestamp}.png"
    ruta_guardado = os.path.abspath(os.path.join(carpeta_destino, nombre_archivo))

    print(f"\n[*] Localizando imagen del CAPTCHA con selector:")
    print(f"    '{selector}'")
    page.wait_for_selector(selector, timeout=12000)
    img_element = page.locator(selector).first

    src = img_element.get_attribute("src")
    if src and "base64," in src:
        print("[*] CAPTCHA detectado en formato Base64. Decodificando...")
        _, b64data = src.split("base64,", 1)
        with open(ruta_guardado, "wb") as f:
            f.write(base64.b64decode(b64data))
    else:
        print("[*] Guardando captura del elemento de imagen...")
        img_element.screenshot(path=ruta_guardado)

    # Copia fija para visualización rápida del usuario
    ruta_fija = os.path.abspath(os.path.join(carpeta_destino, "captcha_actual.png"))
    with open(ruta_guardado, "rb") as f_in, open(ruta_fija, "wb") as f_out:
        f_out.write(f_in.read())

    tamano = os.path.getsize(ruta_guardado)
    print(f"[OK] Imagen guardada exitosamente en la carpeta captchas/:")
    print(f"     -> Archivo con fecha: {ruta_guardado}")
    print(f"     -> Archivo actual:    {ruta_fija}")
    print(f"     -> Tamaño: {tamano} bytes")

    return ruta_guardado


def resolver_captcha(captcha_image_path: str) -> str:
    """
    Resuelve el CAPTCHA numérico de 3 dígitos de forma 100% local con EasyOCR.
    Aplica aislamiento de color azul para suprimir las líneas grises de ruido
    del fondo y reescala 3x para obtener una precisión óptima.
    """
    print("\n" + "=" * 55)
    print("[*] Procesando CAPTCHA localmente con EasyOCR...")
    print("=" * 55)

    reader = obtener_reader_easyocr()

    # 1. Leer imagen
    img = cv2.imread(captcha_image_path)
    if img is None:
        img = np.array(Image.open(captcha_image_path).convert("RGB"))
        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    # 2. Filtrar el color azul característico de los números de Callao
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lower_blue = np.array([90, 50, 50])
    upper_blue = np.array([140, 255, 255])
    mask_blue = cv2.inRange(hsv, lower_blue, upper_blue)

    # Si detectó píxeles azules, invertir máscara (dígitos negros sobre fondo blanco)
    if np.sum(mask_blue > 0) > 50:
        procesada = cv2.bitwise_not(mask_blue)
    else:
        procesada = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 3. Reescalar 3x para que el OCR trabaje con alta resolución
    alto, ancho = procesada.shape[:2]
    grande = cv2.resize(procesada, (ancho * 3, alto * 3), interpolation=cv2.INTER_NEAREST)

    temp_proc = os.path.abspath("temp_ocr_proc.png")
    cv2.imwrite(temp_proc, grande)

    try:
        # Lectura con lista blanca de números
        results = reader.readtext(temp_proc, detail=1, allowlist="0123456789")

        if not results:
            results = reader.readtext(temp_proc, detail=1)

        # Ordenar detecciones de izquierda a derecha (coordenada X)
        results_ordenados = sorted(results, key=lambda item: item[0][0][0])
        codigo = "".join([re.sub(r"\D", "", item[1]) for item in results_ordenados])

        print(f"[*] Detecciones ordenadas: {[(item[1], round(float(item[2]), 2)) for item in results_ordenados]}")

        if len(codigo) == 3 and codigo.isdigit():
            print(f"[OK] Código CAPTCHA resuelto: [{codigo}]")
            return codigo
        elif len(codigo) > 3:
            codigo_3 = codigo[:3]
            print(f"[OK] Código CAPTCHA (primeros 3 dígitos): [{codigo_3}]")
            return codigo_3

        # Si el filtro fue muy estricto, reintento sobre imagen original reescalada
        im_pil = Image.open(captcha_image_path).convert("RGB")
        im_pil_large = im_pil.resize((im_pil.width * 3, im_pil.height * 3), Image.Resampling.LANCZOS)
        im_pil_large.save(temp_proc)
        results_fb = reader.readtext(temp_proc, detail=1, allowlist="0123456789")
        results_fb_ord = sorted(results_fb, key=lambda item: item[0][0][0])
        codigo_fb = "".join([re.sub(r"\D", "", item[1]) for item in results_fb_ord])

        if len(codigo_fb) >= 3:
            res_final = codigo_fb[:3]
            print(f"[OK] Código CAPTCHA por respaldo: [{res_final}]")
            return res_final

        raise ValueError(f"No fue posible extraer un código de 3 dígitos. Obtenido: '{codigo}'")

    finally:
        if os.path.exists(temp_proc):
            os.remove(temp_proc)


def consultar_papeletas(placa: str, headless: bool = False):
    """
    Flujo automatizado completo:
    1. Crea y gestiona la carpeta 'profile/' para persistir cookies y almacenamiento.
    2. Navega a https://pagopapeletascallao.pe/ con Camoufox y pausas humanizadas.
    3. Escribe la placa en #valor_busqueda.
    4. Descarga la imagen del CAPTCHA en 'captchas/'.
    5. Resuelve el código numérico de 3 dígitos de forma 100% local con EasyOCR.
    6. Escribe el código en #captcha.
    7. Clic en Buscar (#idBuscar) y espera 5 segundos reglamentarios.
    8. Guarda la captura final y actualiza 'profile/storage_state.json'.
    """
    placa_limpia = placa.strip().upper().replace(" ", "").replace("-", "")
    print("=" * 65)
    print(f"  CONSULTA DE PAPELETAS CALLAO")
    print(f"  Placa: {placa_limpia}")
    print("=" * 65)

    base_dir = os.path.dirname(os.path.abspath(__file__))

    # 1. Crear y gestionar la carpeta profile/
    carpeta_perfil = os.path.join(base_dir, "profile")
    os.makedirs(carpeta_perfil, exist_ok=True)
    archivo_estado = os.path.join(carpeta_perfil, "storage_state.json")
    print(f"[*] Carpeta de perfil verificada: {carpeta_perfil}")

    # Carpeta captchas/
    carpeta_captchas = os.path.join(base_dir, "captchas")
    os.makedirs(carpeta_captchas, exist_ok=True)

    # Opciones de contexto (cargar estado previo si existe)
    context_options = {}
    if os.path.exists(archivo_estado):
        print(f"[*] Cargando sesión previa desde: {archivo_estado}")
        context_options["storage_state"] = archivo_estado

    with Camoufox(
        headless=headless,
        humanize=2.0,       # Simulación de curvas de Bézier y tiempos de reacción humanos
        os="windows",
        enable_cache=True   # Habilita cache de disco
    ) as browser:
        context = browser.new_context(**context_options)
        page = context.new_page()

        try:
            # 2. Navegar a Callao
            url_callao = "https://pagopapeletascallao.pe/"
            print(f"\n[*] Navegando a {url_callao}...")
            page.goto(url_callao, wait_until="networkidle", timeout=35000)
            pausar(2.0, "Esperando estabilidad del portal")

            # 3. Colocar placa en #valor_busqueda
            selector_placa = "#valor_busqueda"
            print(f"[*] Escribiendo placa '{placa_limpia}' en '{selector_placa}'...")
            page.wait_for_selector(selector_placa, timeout=10000)
            input_placa = page.locator(selector_placa).first
            input_placa.hover()
            pausar(0.5)
            input_placa.click()
            input_placa.fill(placa_limpia)
            pausar(1.2, "Pausa tras tipear la placa")

            # 4. Descargar y almacenar imagen en captchas/
            selector_img_captcha = "body > div.container > div.row.align-items-end > div:nth-child(3) > p > img"
            ruta_imagen = guardar_imagen_captcha(page, selector_img_captcha, carpeta_captchas, placa_limpia)
            pausar(1.5, "Pausa tras guardar imagen")

            # 5. Resolver CAPTCHA de forma local con EasyOCR
            codigo_captcha = resolver_captcha(ruta_imagen)

            # 6. Colocar el código en #captcha
            selector_input_captcha = "#captcha"
            print(f"\n[*] Ingresando código '{codigo_captcha}' en '{selector_input_captcha}'...")
            page.wait_for_selector(selector_input_captcha, timeout=8000)
            input_captcha = page.locator(selector_input_captcha).first
            input_captcha.hover()
            pausar(0.5)
            input_captcha.click()
            input_captcha.fill(codigo_captcha)
            pausar(1.2, "Pausa tras ingresar el código")

            # 7. Clic en Buscar (#idBuscar) y esperar 5 segundos
            selector_btn_buscar = "#idBuscar"
            print(f"[*] Haciendo clic en Buscar ('{selector_btn_buscar}')...")
            btn_buscar = page.locator(selector_btn_buscar).first
            btn_buscar.hover()
            pausar(0.6)
            btn_buscar.click()

            print("\n[*] Esperando 5 segundos reglamentarios para que cargue la respuesta...")
            pausar(5.0, "Tiempo de espera tras consulta")

            # 8. Guardar captura final
            nombre_captura = f"resultado_{placa_limpia}.png"
            page.screenshot(path=nombre_captura)
            print(f"\n[OK] Captura del resultado guardada en: '{nombre_captura}'")

            # Guardar estado y cookies en profile/
            context.storage_state(path=archivo_estado)
            print(f"[OK] Sesión y cookies actualizados en: '{archivo_estado}'")

            # Analizar respuesta
            contenido = page.inner_text("body").lower()
            if "incorrecto" in contenido:
                print("[!] Respuesta: El portal indicó que el CAPTCHA fue incorrecto.")
            elif "no se encontraron" in contenido or "sin registros" in contenido:
                print(f"[OK] El vehículo con placa {placa_limpia} no registra papeletas pendientes.")
            else:
                print(f"[OK] Consulta completada satisfactoriamente para la placa {placa_limpia}.")

        except Exception as err:
            print(f"\n[ERROR] Ocurrió un error en el proceso: {err}")
            raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Consulta automatizada de papeletas de Callao con Camoufox y EasyOCR."
    )
    parser.add_argument("placa", nargs="?", help="Placa vehicular (ej: ABC-123 o ABC123)")
    parser.add_argument("--headless", action="store_true", help="Ejecutar sin mostrar la ventana del navegador")

    args = parser.parse_args()

    placa_input = args.placa
    if not placa_input:
        placa_input = input("Ingrese la placa vehicular a consultar: ").strip()

    if not placa_input:
        print("[!] Error: No se ingresó ninguna placa.")
        sys.exit(1)

    consultar_papeletas(placa_input, headless=args.headless)
